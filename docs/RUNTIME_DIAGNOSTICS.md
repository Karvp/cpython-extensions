# Runtime qualification and diagnostics

`cpython-extensions` depends intentionally on CPython 3.13 implementation details. Runtime qualification detects unsupported structural changes before the package accepts transformations.

## Import-time checks

`import python_extensions` runs one bounded, cached core suite using package-owned synthetic code. It checks:

- CPython implementation and the supported 3.13 line;
- wordcode alignment and required opcodes;
- `CodeType.replace` stability;
- exception-table decoding;
- the shared CFG/stack verifier;
- portable switch compilation/execution;
- goto runtime prerequisites.

Core failure raises `RuntimeQualificationError`. Failure state retains detached exception type/message information rather than traceback frames.

## Lazy and full checks

Some checks remain deferred because they load optional dependencies or touch mutation-sensitive live internals.

```python
from python_extensions import runtime_diagnostics

core = runtime_diagnostics()
full = runtime_diagnostics(full=True)
```

`full=True` additionally qualifies:

- live adaptive-buffer layout when supported;
- optional native `_livegate` behavior when present;
- `bytecode>=0.17,<0.18`;
- inline bytecode decoding;
- specialization through package-owned synthetic partial evaluation.

Free-threaded CPython reports live support as unsupported rather than importing the native accelerator.

## Result shape

The function returns a detached dictionary. Typical fields include:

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

Status values are descriptive diagnostics, not a versioned numeric protocol. Do not write application logic that depends on the exact wording of a status string.

## Caching and retention

Core and lazy qualification are synchronized and run at most once after reaching a terminal state. Returned dictionaries can be mutated by the caller without changing cached state.

The bytecode verifier has a separate bounded identity/weak-reference cache so verification reuse cannot retain transformed code indefinitely.

## Application-code boundary

Import qualification never invokes application functions to decide whether the interpreter is supported. First-use decorators may inspect the function explicitly supplied for transformation; that is normal transformation behavior, not runtime probing.

Network probes, unrelated filesystem probes, arbitrary application calls, unbounded retained state, or machine-specific timing thresholds do not belong in runtime qualification.

## Operational use

Ordinary applications need no explicit diagnostic call. For CI/deployment certification or a bug report:

```bash
python - <<'PY'
from pprint import pprint
from python_extensions import runtime_diagnostics
pprint(runtime_diagnostics(full=True))
PY
```

Record the result with the exact Python version, OS/architecture, package version, and installation form (wheel or source build).

## Relationship to generated-code verification

Runtime qualification asks whether the interpreter/build fits the package's implementation assumptions. `verify_code()` asks whether a particular generated code object is structurally valid. Both checks matter; neither substitutes for the other.
