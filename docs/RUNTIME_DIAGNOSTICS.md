# Runtime qualification and diagnostics

Version **1.3.0** introduces bounded automatic environment/runtime qualification for `cpython-extensions`. The package depends intentionally on CPython 3.13 implementation details, so unsupported interpreter changes should be detected before decorators start rewriting application functions.

## Import-time contract

`import python_extensions` runs one cached core qualification suite. The suite executes only package-owned synthetic code and checks:

- CPython implementation and the `3.13.x` minor-version boundary;
- two-byte instruction alignment / even wordcode length;
- required CPython opcodes;
- `CodeType.replace` stability for an unchanged code object;
- CPython exception-table decoding;
- the shared CFG/stack verifier on package-owned code;
- real portable-switch compilation and execution;
- goto runtime opcode prerequisites.

If a core check fails, import raises `RuntimeQualificationError`. A failed qualification is cached as detached `(exception type, message)` metadata rather than retaining the original traceback and its frames. Later attempts fail consistently.

## Lazy and exhaustive checks

Root import deliberately does not force every subsystem into memory. The project historically allows switch/goto usage from a source checkout before the `bytecode` dependency is installed, and live-switch layout checks can touch mutation-sensitive CPython internals. Those checks remain deferred.

```python
from python_extensions import runtime_diagnostics

core = runtime_diagnostics()
full = runtime_diagnostics(full=True)
```

`full=True` additionally:

- reruns package-owned portable switch execution as part of switch qualification;
- validates live adaptive-buffer layout when the build is GIL-enabled;
- validates the optional native `_livegate` dispatcher when present;
- validates `bytecode>=0.17,<0.18`;
- imports and qualifies inline bytecode decoding;
- imports and qualifies specialization via a package-owned partial-evaluation probe.

On free-threaded CPython, live layout/native status is reported as `unsupported-free-threaded`; the probe does not import the unsupported native live extension to change GIL behavior.

## Diagnostics schema

The returned object is an ordinary detached dictionary. Current fields include:

```text
implementation
python_version
free_threaded
wordcode
code_replace
exception_table
verifier
bytecode_dependency
switch_portable
switch_live_layout
switch_native
goto
inline
specialization
```

Feature status values are descriptive strings such as `pass`, `deferred`, `unavailable`, or `unsupported-free-threaded`. Native load/self-test failure may be reported as `unavailable:<ExceptionType>`. Do not parse these strings as a stable numeric protocol; use them for operator diagnostics and bug reports.

Mutating the returned dictionary never changes cached qualification state.

## Caching and retention

Qualification is protected by a process-local reentrant lock. The core suite runs once per process. Lazy feature qualification also runs once after it transitions away from `deferred`.

The shared bytecode verifier separately keeps a bounded 256-entry identity/weakref cache. It intentionally avoids hashing `CodeType` because code constants can contain unhashable objects. Weak references prevent the cache from retaining transformed code objects.

These are optimization/safety caches, not persistent compatibility databases. They are rebuilt in each process.

## Application-code boundary

Runtime qualification must never call user/application functions merely to decide whether the interpreter is supported. Self-tests construct their own synthetic functions or inspect code/layout metadata. First-use specialization/inlining may of course inspect the function the user explicitly asked to transform; that is normal decorator behavior, not import qualification.

A change that introduces arbitrary application calls, unbounded retained state, network/file-system probing unrelated to package code, or machine-specific timing thresholds into qualification violates the 1.3.0 contract.

## Operational use

For ordinary applications, no explicit call is required: core qualification happens at import.

For deployment-image validation, CI, bug reports, and release certification, run:

```bash
python - <<'PY'
from pprint import pprint
from python_extensions import runtime_diagnostics
pprint(runtime_diagnostics(full=True))
PY
```

Record the output together with `python --version`, platform/architecture, package version, and whether the package came from the manylinux wheel or an sdist build.

## Relationship to transformation verification

Runtime qualification answers **“is this interpreter/build within the assumptions we know how to use?”**

`verify_code()` and feature-specific proofs answer **“is this particular generated function structurally valid?”**

Both are required. A successful environment probe never bypasses per-transformation verification, and a verified code object does not expand the documented interpreter support boundary.
