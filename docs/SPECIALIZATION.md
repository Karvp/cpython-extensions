# Specialization and partial evaluation

The public specialization surface consists of `partial()`, `specialize()`, and `hotpath()`. All three preserve a generic or explicit fallback rather than weakening Python semantics to force an optimization.

## `partial()`

```python
from python_extensions import partial

fast_parse = partial(parse, mode="fast")
```

Unlike `functools.partial`, this creates a transformed Python function. Bound parameters are removed from the effective signature, restored as locals in the transformed frame, and exposed to conservative constant propagation/dead-branch elimination.

Use it when a configuration is intentionally fixed for the lifetime of the transformed callable.

Current fail-closed limits include bound cell parameters and partial binding shapes involving variadic `*args`/`**kwargs` that cannot be rewritten safely.

## `specialize()`

```python
from python_extensions import specialize

@specialize(constants={"mode": "fast"}, types={"value": int})
def convert(value, mode="safe"):
    ...
```

A specialization is selected only when its guards match; otherwise the generic function runs.

Supported guard families include:

- explicit constant guards;
- exact runtime type guards;
- combinations of those guards when their semantics can be represented safely.

`dispatch="auto"` prefers an in-code guard for eligible ordinary functions and falls back to wrapper dispatch when required. `max_variants` bounds registered variants.

Bare `@specialize` creates a dispatcher without an initial optimized shape; variants can be added through the dispatcher registration API attached to the transformed function.

## `hotpath()`

```python
from python_extensions import hotpath

@hotpath(
    threshold=64,
    max_variants=1,
    max_profiled_shapes=64,
    policy="speed",
)
def decode(value, mode):
    ...
```

`hotpath()` observes runtime shapes before promoting profitable variants. Profiling is bounded by:

- `threshold`;
- `max_variants`;
- `max_profiled_shapes`;
- `profile_budget` (or a finite derived default).

Megamorphic traffic therefore cannot grow specialization state indefinitely.

For eligible monomorphic ordinary functions, `backend="auto"` can use CPython 3.13 `sys.monitoring` during warm-up and install a verified in-frame dispatcher after promotion. Wrapper dispatch remains the fallback for unsupported shapes, polymorphism, coroutines, metrics, or monitoring-slot conflicts.

## Guard semantics

The optimizer is conservative around operations that can invoke user code. It does not treat arbitrary equality, shadowed builtins, custom metaclass behavior, or unsupported object constants as decoration-time constants merely to create a faster path.

Float/complex constant guards preserve identities where signed zero or NaN behavior would make normal equality insufficient.

A guard miss must remain semantically equivalent to calling the generic function with the original arguments.

## Policies and metrics

`policy="speed"` accepts a variant only when the static simplification justifies its dispatch/profiling overhead under the package's conservative profitability model. `policy="always"` is an explicit request to build supported variants even when a speed win is not established.

`metrics=True` enables additional runtime counters and can change the preferred dispatch backend. Use metrics for diagnosis/qualification rather than assuming they are free on a hot path.

Specialization statistics are exposed on transformed functions; inspect them before concluding that a requested adaptive shape promoted.

## Composition

The canonical pipeline is:

```text
switch -> partial -> inline -> goto -> specialize/hotpath
```

`specialize` and `hotpath` are alternative final layers in `optimize_extensions()` and cannot both be enabled in one composed pipeline.

## Choosing an API

| Goal | Use |
|---|---|
| configuration is known when creating the callable | `partial()` |
| valuable shape is known and needs guarded fallback | `specialize()` |
| valuable shape should be discovered at runtime | `hotpath()` |
| shape is highly polymorphic or unstable | keep the generic function |

Do not specialize solely because a value is frequently observed; specialize when the resulting simplification is meaningful and the guard/fallback contract is appropriate.
