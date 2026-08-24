from __future__ import annotations

import gc
import threading
import types
import weakref

import pytest

import python_extensions
from python_extensions import runtime_diagnostics, verify_code
from python_extensions._core import verify as verify_module
from python_extensions import _runtime


def test_import_runtime_diagnostics_are_cached_and_detached():
    before = _runtime._runtime_probe_run_count()
    first = runtime_diagnostics()
    second = runtime_diagnostics()
    after = _runtime._runtime_probe_run_count()

    assert first == second
    assert first is not second
    assert after == before
    assert first["implementation"] == "CPython"
    assert first["wordcode"] is True
    assert first["code_replace"] is True
    assert first["exception_table"] is True
    assert first["verifier"] == "pass"
    assert first["switch_portable"] == "core-qualified"
    assert first["goto"] == "pass"
    # Lazy features may already have been qualified by tests collected/executed
    # before this one, but they must never regress from pass back to deferred.
    assert first["inline"] in {"deferred", "pass", "unavailable"}
    assert first["specialization"] in {"deferred", "pass", "unavailable"}

    first["switch_portable"] = "tampered"
    assert runtime_diagnostics()["switch_portable"] == "core-qualified"
    full = runtime_diagnostics(full=True)
    assert full["switch_portable"] == "pass"
    assert full["switch_live_layout"] in {"pass", "unsupported-free-threaded"}
    assert full["switch_native"] in {"pass", "unavailable", "unsupported-free-threaded"} or str(full["switch_native"]).startswith("unavailable:")
    assert full["inline"] in {"pass", "unavailable"}
    assert full["specialization"] in {"pass", "unavailable"}


def test_runtime_diagnostics_are_thread_safe_and_once_per_process():
    before = _runtime._runtime_probe_run_count()
    results: list[dict[str, object]] = []
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            results.append(runtime_diagnostics())
        except BaseException as exc:  # pragma: no cover - assertion aid
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(32)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert len(results) == 32
    assert all(result == results[0] for result in results)
    assert _runtime._runtime_probe_run_count() == before


def test_verifier_cache_is_bounded_and_does_not_retain_code_objects():
    namespace: dict[str, object] = {}
    exec("def ephemeral(x):\n    return x + 1\n", namespace)
    function = namespace.pop("ephemeral")
    assert isinstance(function, types.FunctionType)
    code = function.__code__
    reference = weakref.ref(code)
    verify_code(code)
    del function, code
    gc.collect()
    assert reference() is None

    for index in range(400):
        compiled = compile(f"def f_{index}(x):\n    return x + {index}\n", "<cache-test>", "exec")
        function_code = next(
            value for value in compiled.co_consts if isinstance(value, types.CodeType)
        )
        verify_code(function_code)
    gc.collect()
    assert verify_module._verification_cache_size() <= verify_module._VERIFY_CACHE_LIMIT


def test_runtime_diagnostics_do_not_touch_application_callable():
    calls = 0

    def application_function():
        nonlocal calls
        calls += 1
        raise AssertionError("runtime diagnostics executed application code")

    assert callable(application_function)
    runtime_diagnostics()
    assert calls == 0


def test_cached_runtime_failure_is_detached_from_exception_traceback(monkeypatch):
    original_result = _runtime._RESULT
    original_failure = _runtime._FAILURE
    original_count = _runtime._RUN_COUNT
    try:
        monkeypatch.setattr(_runtime, "_RESULT", None)
        monkeypatch.setattr(_runtime, "_FAILURE", None)
        monkeypatch.setattr(_runtime, "_RUN_COUNT", 0)

        class ProbeFailure(RuntimeError):
            pass

        def fail_probe():
            raise ProbeFailure("synthetic qualification failure")

        monkeypatch.setattr(_runtime, "_probe_core", fail_probe)
        with pytest.raises(_runtime.RuntimeQualificationError, match="synthetic qualification failure"):
            _runtime.run_import_self_tests()

        cached = _runtime._FAILURE
        assert cached == ("ProbeFailure", "synthetic qualification failure")
        assert not isinstance(cached, BaseException)

        with pytest.raises(_runtime.RuntimeQualificationError, match="cached ProbeFailure"):
            _runtime.run_import_self_tests()
        assert _runtime._RUN_COUNT == 1
    finally:
        _runtime._RESULT = original_result
        _runtime._FAILURE = original_failure
        _runtime._RUN_COUNT = original_count
