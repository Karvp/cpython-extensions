# Compatibility

Current supported release: **1.3.3**.

## Supported runtime

| Component | Supported boundary |
|---|---|
| Python implementation | CPython |
| Python version | `>=3.13,<3.14` |
| `bytecode` dependency | `>=0.17,<0.18` |
| Default switch path | portable |
| Live switch | CPython 3.13 GIL-enabled builds only |
| Optional native accelerator | platform/compiler dependent |

The project deliberately uses CPython bytecode and exception-table internals. Python source syntax does not imply support on PyPy or another implementation.

## Runtime qualification boundary

Root import validates a bounded set of CPython assumptions before transformations run. `runtime_diagnostics(full=True)` performs deeper lazy checks for live, inline, and specialization support.

Qualification detects known structural incompatibilities; it does not expand the documented support range. A future CPython minor/major line needs explicit regression, verifier, stress, and packaging qualification before support is claimed.

## Free-threaded CPython

Portable functionality can be imported on free-threaded CPython 3.13, but live self-modifying switch is unsupported. The native live accelerator is not imported as a way to silently restore GIL behavior.

## Native live accelerator

`python_extensions._livegate` is optional. `live_engine="auto"` uses it only when present and self-tested. `live_engine="native"` requires it explicitly; absence or qualification failure is an error for that requested engine.

Portable switch does not depend on the native extension.

## Source availability

Switch and goto recognize source-level marker syntax. Functions defined in normal modules provide the most reliable source retrieval and debugging behavior. Generated/REPL/notebook switch functions may need an explicit `source=` string.

## Specialization limits

Partial/specialization logic fails closed for unsupported binding or cell-variable shapes. Current known boundaries include bound cell parameters and partial binding patterns involving variadic `*args`/`**kwargs` that cannot be rewritten safely.

Guard misses and unsupported specialization shapes retain the generic implementation rather than weakening guard semantics.

## Inline binding and mutation

`binding="frozen"` intentionally snapshots eligible target state at decoration time. Use `binding="guarded"` when later rebinding/code/default changes must deoptimize to the ordinary call path.

Guarded binding protects call selection; it is not a synchronization mechanism for concurrent mutation. Applications still need normal synchronization for mutation races they would need to coordinate without this package.

## Build and release boundary

Tagged Linux releases produce a CPython 3.13 manylinux x86-64 wheel plus sdist through the release workflow. Other platforms may install from source when a suitable compiler/toolchain is available; the absence of a platform wheel is not a runtime-support claim by itself.

See [Releasing](RELEASING.md) for the artifact policy.

## Compatibility expansion policy

Adding a new Python version, implementation, dependency major/minor range, free-threaded live mode, or platform binary target requires focused semantic tests plus the relevant stress/differential and installed-artifact validation. Compatibility is never inferred solely from a passing smoke test.
