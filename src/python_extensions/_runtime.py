"""Bounded import-time runtime qualification for :mod:`python_extensions`.

The package intentionally depends on CPython implementation details.  This
module centralizes small, deterministic self-tests so unsupported interpreter
layouts fail before a decorator starts transforming application code.  Probes
only execute package-owned synthetic functions and never call user functions.
"""
from __future__ import annotations

import dis
import importlib
import platform
import sys
import sysconfig
import threading
from dataclasses import asdict, dataclass
from types import MappingProxyType
from typing import Any


class RuntimeQualificationError(RuntimeError):
    """Raised when the active interpreter cannot satisfy the supported contract."""


@dataclass(frozen=True)
class RuntimeDiagnostics:
    implementation: str
    python_version: str
    free_threaded: bool
    wordcode: bool
    code_replace: bool
    exception_table: bool
    verifier: str
    bytecode_dependency: str
    switch_portable: str
    switch_live_layout: str
    switch_native: str
    goto: str
    inline: str
    specialization: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


_LOCK = threading.RLock()
_RESULT: RuntimeDiagnostics | None = None
_FAILURE: tuple[str, str] | None = None
_RUN_COUNT = 0
_LAZY_STATUS = {"inline": "deferred", "specialization": "deferred", "bytecode_dependency": "deferred"}


def _probe_core() -> tuple[bool, bool, bool]:
    if platform.python_implementation() != "CPython":
        raise RuntimeQualificationError("cpython-extensions requires CPython")
    if sys.version_info[:2] != (3, 13):
        raise RuntimeQualificationError(
            f"cpython-extensions requires CPython 3.13.x, got {sys.version.split()[0]}"
        )

    def probe(value: int = 3) -> int:
        try:
            return value + 1
        except Exception:
            return -1

    instructions = tuple(dis.get_instructions(probe, adaptive=False, show_caches=True))
    if not instructions or any(item.offset % 2 for item in instructions):
        raise RuntimeQualificationError("unexpected CPython instruction alignment")
    if len(probe.__code__.co_code) % 2:
        raise RuntimeQualificationError("unexpected odd-length CPython wordcode")
    required = {"RESUME", "LOAD_FAST", "RETURN_VALUE", "JUMP_FORWARD", "JUMP_BACKWARD"}
    missing = sorted(required - dis.opmap.keys())
    if missing:
        raise RuntimeQualificationError("required CPython opcodes unavailable: " + ", ".join(missing))

    replaced = probe.__code__.replace(co_name=probe.__code__.co_name)
    if replaced.co_code != probe.__code__.co_code:
        raise RuntimeQualificationError("CodeType.replace altered unchanged bytecode")

    entries = tuple(getattr(dis.Bytecode(probe), "exception_entries", ()))
    if not entries:
        raise RuntimeQualificationError("CPython 3.13 exception-table decoding unavailable")

    # Exercise the package's shared CFG/stack verifier on package-owned code.
    # This proves the core analysis layer before any application decorator runs.
    from ._core import verify_code
    verification = verify_code(probe.__code__)
    if not verification.valid:
        raise RuntimeQualificationError("shared bytecode verifier self-test failed")
    return True, True, True


def _dependency_status() -> str:
    from importlib import metadata
    try:
        value = metadata.version("bytecode")
    except metadata.PackageNotFoundError:
        return "unavailable"
    parts = value.split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return value
    if (major, minor) < (0, 17) or (major, minor) >= (0, 18):
        raise RuntimeQualificationError(
            f"bytecode>=0.17,<0.18 is required, found {value}"
        )
    return value


def _feature_probes() -> tuple[str, str, str, str, str, str]:
    # Root import validates the interpreter and the package's shared verifier,
    # then checks the lightweight goto opcode contract.  Compiling a complete
    # synthetic switch adds roughly another full decorator invocation to every
    # process startup, so that semantic execution probe belongs to the explicit
    # exhaustive tier below.  ``switch_portable="core-qualified"`` means the
    # portable compiler's shared CPython prerequisites passed; ``full=True``
    # upgrades it to ``pass`` after a real package-owned compile/execute test.
    goto_mod = importlib.import_module(".goto", __package__)
    goto_mod._require_runtime()
    return "core-qualified", "deferred", "deferred", "pass", "deferred", "deferred"


def _qualify_switch_features(*, portable_only: bool = False) -> tuple[str, str, str]:
    switch_mod = importlib.import_module(".switch", __package__)
    namespace: dict[str, Any] = {}
    source = (
        "def _px_switch_probe(value):\n"
        "    with switch(value):\n"
        "        if case(1):\n"
        "            return 7\n"
        "        if case():\n"
        "            return 9\n"
    )
    exec(source, {"switch": switch_mod.switch, "case": switch_mod.case}, namespace)
    switch_probe = switch_mod.enable_switch(mode="portable", source=source)(namespace["_px_switch_probe"])
    if switch_probe(1) != 7 or switch_probe(2) != 9:
        raise RuntimeQualificationError("portable switch runtime self-test failed")
    portable = "pass"

    if portable_only:
        return portable, "deferred", "deferred"
    if bool(sysconfig.get_config_var("Py_GIL_DISABLED")):
        return portable, "unsupported-free-threaded", "unsupported-free-threaded"
    switch_mod._self_test_live_layout()
    live = "pass"
    if getattr(switch_mod, "_native_livegate", None) is None:
        native = "unavailable"
    else:
        try:
            switch_mod._self_test_native_livegate()
        except Exception as exc:
            native = f"unavailable:{type(exc).__name__}"
        else:
            native = "pass"
    return portable, live, native


def qualify_lazy_feature(feature: str) -> str:
    """Qualify a lazy subsystem exactly when it becomes relevant."""
    if feature not in {"inline", "specialization"}:
        raise ValueError("feature must be 'inline' or 'specialization'")
    with _LOCK:
        current = _LAZY_STATUS[feature]
        if current != "deferred":
            return current
        dependency = _dependency_status()
        _LAZY_STATUS["bytecode_dependency"] = dependency
        if dependency == "unavailable":
            _LAZY_STATUS[feature] = "unavailable"
            return "unavailable"
        try:
            if feature == "inline":
                module = importlib.import_module(".inline", __package__)
                module._require_runtime()
                from bytecode import Bytecode
                def probe(x):
                    return x + 1
                if not Bytecode.from_code(probe.__code__):
                    raise RuntimeQualificationError("inline bytecode decode self-test failed")
            else:
                module = importlib.import_module("._specialize", __package__)
                def probe(value: int, mode: str = "safe") -> int:
                    if mode == "fast":
                        return value + 1
                    return value - 1
                transformed = module.partial(probe, mode="fast")
                if transformed(4) != 5:
                    raise RuntimeQualificationError("specialization self-test returned wrong result")
        except ModuleNotFoundError as exc:
            if exc.name == "bytecode":
                _LAZY_STATUS[feature] = "unavailable"
                return "unavailable"
            raise
        _LAZY_STATUS[feature] = "pass"
        return "pass"


def run_import_self_tests() -> RuntimeDiagnostics:
    """Run and cache the bounded import-time qualification suite exactly once."""
    global _RESULT, _FAILURE, _RUN_COUNT
    if _RESULT is not None:
        return _RESULT
    if _FAILURE is not None:
        kind, message = _FAILURE
        raise RuntimeQualificationError(f"cached {kind}: {message}")
    with _LOCK:
        if _RESULT is not None:
            return _RESULT
        if _FAILURE is not None:
            kind, message = _FAILURE
            raise RuntimeQualificationError(f"cached {kind}: {message}")
        _RUN_COUNT += 1
        try:
            wordcode, code_replace, exception_table = _probe_core()
            dependency = "deferred"
            portable, live, native, goto_status, inline_status, specialization_status = _feature_probes()
            result = RuntimeDiagnostics(
                implementation=platform.python_implementation(),
                python_version=platform.python_version(),
                free_threaded=bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
                wordcode=wordcode,
                code_replace=code_replace,
                exception_table=exception_table,
                verifier="pass",
                bytecode_dependency=dependency,
                switch_portable=portable,
                switch_live_layout=live,
                switch_native=native,
                goto=goto_status,
                inline=inline_status,
                specialization=specialization_status,
            )
        except BaseException as exc:
            # Cache only detached failure metadata. Retaining an exception would
            # retain its traceback frames and defeat the package's bounded-state
            # import contract.
            _FAILURE = (type(exc).__name__, str(exc))
            if isinstance(exc, RuntimeQualificationError):
                raise
            raise RuntimeQualificationError(str(exc)) from exc
        _RESULT = result
        return result


def runtime_diagnostics(*, full: bool = False) -> dict[str, Any]:
    """Return a detached runtime-qualification snapshot.

    ``full=True`` also imports and qualifies the historically lazy inline and
    specialization subsystems. The default preserves low root-import overhead.
    """
    result = run_import_self_tests().as_dict()
    if full:
        portable, live, native = _qualify_switch_features()
        result["switch_portable"] = portable
        result["switch_live_layout"] = live
        result["switch_native"] = native
        qualify_lazy_feature("inline")
        qualify_lazy_feature("specialization")
    result["bytecode_dependency"] = _LAZY_STATUS["bytecode_dependency"]
    result["inline"] = _LAZY_STATUS["inline"]
    result["specialization"] = _LAZY_STATUS["specialization"]
    return result


def _runtime_probe_run_count() -> int:
    """Internal test hook; not part of the public API."""
    return _RUN_COUNT


__all__ = [
    "RuntimeDiagnostics",
    "RuntimeQualificationError",
    "run_import_self_tests",
    "runtime_diagnostics",
    "qualify_lazy_feature",
]
