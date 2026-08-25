# cpython-extensions / `python_extensions` 1.3.3 — Comprehensive Guide

`cpython-extensions` is a CPython 3.13 library for table-backed switch dispatch, guarded specialization/partial evaluation, bytecode-level function inlining, and validated local goto. The package uses CPython internals deliberately and fails closed when it cannot prove a transformation safe for the selected mode.

The PyPI distribution is `cpython-extensions`; code imports `python_extensions`.

## 1. Installation

```bash
python -m pip install cpython-extensions
```

Source checkout:

```bash
git clone https://github.com/Karvp/cpython-extensions.git
cd cpython-extensions
python -m venv .venv
python -m pip install -e ".[dev]"
python -m pytest
```

Supported runtime: CPython `>=3.13,<3.14`. Inline and specialization use `bytecode>=0.17,<0.18`. The optional `_livegate` C extension accelerates explicit live switch modes; it is not required for portable switch or goto.

## 2. Safe starting defaults

```python
from python_extensions import (
    case, fallthrough, switch, enable_switch,
    partial, specialize, hotpath,
    inline_function, inline_calls,
    enable_goto,
    optimize_extensions,
    explain_extensions, verify_code,
    runtime_diagnostics,
)
```

| Feature | Starting point | Contract |
|---|---|---|
| switch | `mode="auto"` | portable unless live is explicitly requested/eligible |
| switch keys | `case_key_mode="python"` | normal Python mapping hash/equality |
| partial | explicit frozen arguments | configuration snapshot |
| specialize | explicit constants/types | guarded variant + generic fallback |
| hotpath | `policy="speed"` | bounded adaptive discovery |
| inline | `policy="speed"` | skip unprofitable/unsupported expansions |
| inline binding | `binding="frozen"` | decoration-time target snapshot |
| goto | `mode="strict"` | reject invalid stack/exception-region edges |
| composition | `optimize_extensions(...)` | fixed verified order |

Use `binding="guarded"` instead of frozen binding when the inline target may be rebound or reconfigured after decoration.

## 3. Switch

### Basic routing

```python
from python_extensions import case, enable_switch, switch

@enable_switch
def classify(token):
    with switch(token):
        if case("start", "run"):
            return "active"
        if case("stop"):
            return "inactive"
        if case():
            return "unknown"
```

The switch subject is evaluated once. Portable lowering preserves Python mapping-style hash/equality behavior. User `__hash__`/`__eq__` exceptions are not swallowed merely to force a default route.

### Exact-type keys

Python mappings treat `1`, `1.0`, and `True` as equal keys. Use typed identity when a protocol must distinguish them:

```python
@enable_switch(case_key_mode="typed")
def decode(value):
    with switch(value):
        if case(1):
            return "int"
        if case(1.0):
            return "float"
        if case(True):
            return "bool"
        if case():
            return "other"
```

### Guards and fallthrough

`case(*values, when=condition)` adds a guard. `fallthrough()` explicitly continues into the next route body where that source shape is valid.

```python
from python_extensions import fallthrough

@enable_switch
def permissions(role):
    out = []
    with switch(role):
        if case("admin"):
            out.append("admin")
            fallthrough()
        if case("staff"):
            out.append("staff")
            fallthrough()
        if case("user"):
            out.append("user")
    return out
```

Invalid fallthrough placement fails during transformation.

### Portable and live modes

`mode="auto"` is the default and prefers portable lowering. `mode="portable"` forces it.

Live modes (`isolated`, `per_call`, `thread_local`, `fast`) are explicit low-level choices for repeated heterogeneous routing inside one outer call. Their concurrency/re-entry contracts differ; see [Live switch](LIVE_SWITCH.md).

An explicit `live_threshold=` does not force live solely from route count. Compact portable direct/expression/statement-template plans can veto live selection.

### Live engine

For live modes, `live_engine="auto"` prefers the optional native `_livegate` dispatcher after self-test and otherwise can use ctypes. `live_engine="native"` requires the accelerator. `live_engine="ctypes"` is primarily useful as a fallback/diagnostic comparison.

Live switch is unsupported on free-threaded CPython 3.13.

### Generated/interactive source

Switch transformation normally retrieves source using inspection. Generated, frozen, REPL, or notebook functions may need exact source supplied through `source=`. Normal module definitions remain preferable for debugging, traceback, coverage, and deployment behavior.

## 4. Partial evaluation

```python
from python_extensions import partial

fast_parse = partial(parse, mode="fast")
```

`partial()` produces a transformed Python function rather than a wrapper. Bound parameters are removed from the effective signature and restored as frame locals so conservative simplification can use them.

Use it only when the configuration is intentionally fixed. Unsupported binding/cell shapes fail closed; current limitations include bound cell parameters and variadic partial-binding cases that cannot be rewritten safely.

## 5. Guarded specialization

```python
from python_extensions import specialize

@specialize(constants={"mode": "fast"}, types={"value": int})
def convert(value, mode="safe"):
    ...
```

A variant runs only when its guards match. Otherwise the generic function is called with the original arguments.

`dispatch="auto"` uses an in-code guard for eligible ordinary functions and wrapper dispatch when necessary. `max_variants` bounds the number of variants.

The optimizer is conservative around arbitrary user equality, custom metaclasses, shadowed builtins, and object constants whose comparison could invoke user code.

## 6. Adaptive hot paths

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

`hotpath()` observes runtime shapes and promotes only within finite limits. `max_profiled_shapes` and `profile_budget` prevent unbounded megamorphic state.

Eligible monomorphic ordinary functions can use `sys.monitoring` during warm-up and later install a verified in-frame dispatcher. Wrapper fallback covers unsupported shapes, polymorphism, coroutines, metrics, and monitoring conflicts.

Use explicit `specialize()` when you already know the valuable shape; use `hotpath()` when discovery is genuinely useful.

See [Specialization](SPECIALIZATION.md).

## 7. Function inlining

### Register and transform

```python
from python_extensions import inline_calls, inline_function

@inline_function(register_only=True)
def affine(x, scale=7, bias=3):
    return x * scale + bias

@inline_calls(policy="speed")
def hot_path(x):
    return affine(x) + affine(x + 1)
```

`register_only=True` registers the helper without rewriting it. `inline_calls()` transforms eligible registered direct calls in the caller.

### Speed versus forced policy

- `policy="speed"` — conservative default; may keep an ordinary call.
- `policy="always"` — request supported expansion even when a runtime speed win is not established.

Inlining can increase code size and decoration time. A skipped call is often the correct result.

### Frozen binding

```python
@inline_calls(policy="speed", binding="frozen")
def stable_path(x):
    return affine(x)
```

Frozen binding intentionally snapshots the eligible target state used by the cloned body. Use it for private helpers that will not be patched after decoration.

### Guarded binding

```python
@inline_calls(policy="speed", binding="guarded")
def plugin_path(x):
    return affine(x)
```

Guarded binding checks the relevant callable state and uses the inline fast path only while it still matches. A mismatch deoptimizes to the ordinary call path using the callable already loaded for that invocation.

Use guarded binding when globals/closures, function code/defaults, descriptors, partials, or callable targets may change after decoration.

Guarded binding is not a transaction or synchronization primitive. Concurrent target mutation still requires the same application-level synchronization an ordinary call would require.

### Frozen dependencies

`freeze_globals=True` and `freeze_closures=True` are explicit snapshot tools for otherwise incompatible environments. They do not become dynamic again merely because outer call binding is guarded. Use them only when snapshot semantics are intentional.

### Shared inline regions

Large helpers repeated many times can be marked `shared_region=True` and used with `shared_regions="auto"`. Eligible call sites route through one appended cloned body instead of duplicating it at each site.

If sharing cannot preserve the call shape safely, the transformer falls back to duplicated inlining or an ordinary call.

### Expansion limits

Inlining is bounded by expansion count, growth factor, and final code-size limits. Keep those limits finite for generated or untrusted build input and raise them only after measuring decoration time, code size, and runtime behavior.

## 8. Goto

```python
from python_extensions import enable_goto

@enable_goto
def sum_to(n):
    total = 0
    label .loop
    if n <= 0:
        goto .done
    total += n
    n -= 1
    goto .loop
    label .done
    return total
```

Strict mode validates synthetic jumps against the final CFG and CPython exception-region protection. Missing/duplicate labels, invalid stack edges, and unsafe protected-region transitions fail explicitly.

`mode="unsafe"` is an escape hatch for controlled experiments. It should not be used simply to silence a strict-mode error.

Prefer ordinary loops/branches when they are clearer. Goto is most appropriate for generated parsers, interpreters, and explicit state-machine control flow.

## 9. Composition

Use `optimize_extensions()` instead of guessing decorator order:

```python
from python_extensions import optimize_extensions

@optimize_extensions(
    switch={"mode": "auto", "case_key_mode": "typed"},
    partial={"mode": "fast"},
    inline={"policy": "speed", "binding": "guarded"},
    goto={"mode": "strict"},
    specialize={"types": {"value": int}},
)
def execute(opcode, value, mode="safe"):
    ...
```

The fixed order is:

```text
switch -> partial -> inline -> goto -> specialize/hotpath -> verify
```

`specialize` and `hotpath` cannot both be enabled in one pipeline. Bare `@optimize_extensions` performs no guessed optimization.

## 10. Runtime qualification

Importing `python_extensions` runs bounded package-owned checks of the supported CPython 3.13 runtime assumptions before application decorators execute.

```python
from python_extensions import runtime_diagnostics

print(runtime_diagnostics())
print(runtime_diagnostics(full=True))
```

The full probe additionally qualifies live layout/native support and the lazy bytecode-dependent inline/specialization subsystems. Returned dictionaries are detached snapshots; state is cached per process.

See [Runtime diagnostics](RUNTIME_DIAGNOSTICS.md).

## 11. Verification and reports

```python
from python_extensions import explain_extensions, verify_code

result = verify_code(my_function.__code__)
assert result.valid
print(explain_extensions(my_function))
```

Transformed functions also expose subsystem-specific metadata/stats. Use them to answer whether a requested optimization actually happened and why another shape was declined.

For inline tuning, inspect `__inline_stats__` rather than assuming every registered call was expanded.

## 12. Inline registry lifecycle

```python
from python_extensions import (
    registered_inline_functions,
    unregister_inline_function,
    clear_inline_registry,
)
```

Registry lifecycle is synchronized and uses weak-reference cleanup. Tests/plugins that register helpers dynamically should unregister their own entries at a known lifecycle boundary.

`clear_inline_registry()` is process-global; avoid calling it from a generic fixture when unrelated modules depend on registered helpers.

## 13. Production patterns

### Large command/protocol router

Use portable switch when you want case-oriented source with table-class routing and ordinary concurrency semantics.

### Dense interpreter/parser loop

Start with portable switch. Compare explicit live mode only when one outer call performs many heterogeneous dispatches and dispatch cost is material.

### Stable private helper

Use frozen inlining when the helper is an immutable implementation detail and profiling shows call removal is worthwhile.

### Plugin/hot-reload helper

Use guarded binding. If guard overhead makes the site unprofitable under `policy="speed"`, keep the ordinary call.

### Generated state machine

Use strict goto when labels make generated control flow materially simpler and the resulting CFG remains valid.

## 14. Performance methodology

Use three levels:

1. **Normal Python vs extension support** on a representative workload.
2. **Extension mode/backend comparison** if the feature is useful and has multiple implementations.
3. **Release-to-release construction/profiling overhead** when evaluating implementation changes.

The retained primary benchmark uses a 1,024-route source router and a hand-written dictionary control. Its purpose is to show that large declarative switch source can reach dictionary-class dispatch rather than pay linear branch depth. Exact results and reproduction commands are kept in [benchmarks/README.md](../benchmarks/README.md), not duplicated here.

When benchmarking an application, measure separately:

- decoration/import cost;
- steady-state runtime;
- code-size/cache effects.

Validate outputs first, use the same Python build, warm functions, use multiple samples/processes, and include misses/errors/negative controls that represent real traffic.

Do not optimize solely from bytecode length or a single best timing.

## 15. Threading, async, recursion, and multiprocessing

- Portable switch is the default for shared/reentrant/async code.
- Live modes have explicit concurrency/re-entry contracts; `fast` requires a proven single-active-call model.
- Live switch is unsupported on free-threaded CPython 3.13.
- Guarded inline checks do not add registry locks to the runtime fast path.
- Adaptive hotpath state is bounded.
- Multiprocessing follows normal module import behavior; define transformed functions reproducibly in worker-imported modules.

## 16. Common failure modes

| Symptom | Likely cause | Preferred response |
|---|---|---|
| switch cannot inspect source | interactive/generated function | define in a module or supply exact `source=` |
| `1`, `1.0`, `True` share a case | Python mapping equality | use `case_key_mode="typed"` when type is part of the key |
| frozen inline caller ignores later patch | snapshot semantics | use guarded binding before decorating the caller |
| guarded speed policy leaves normal call | guard cost exceeds conservative benefit | keep CALL unless profiling justifies `always` |
| large caller decorates slowly | code duplication / expensive eligible passes | use shared regions, split generated code, or lower expansion limits |
| cross-module inline helper is declined | environment merge is unsafe | keep CALL or intentionally freeze dependencies |
| strict goto rejects jump | invalid stack/exception edge | restructure control flow |
| inline/specialization import fails | `bytecode` dependency missing/incompatible | install normal declared dependencies |
| native live unavailable | accelerator absent or self-test failed | use `auto`/`ctypes`/portable or rebuild appropriately |
| hotpath never promotes | unstable/unprofitable shape or budget exhausted | inspect stats; use explicit specialization if appropriate |
| runtime qualification fails | unsupported CPython/build assumption | do not bypass; capture diagnostics and report |

## 17. Public API summary

### Switch

```text
enable_switch(
    func=None, /, *,
    mode="auto",
    source=None,
    live_threshold=None,
    portable_match_threshold=5,
    max_cached_depth=16,
    case_key_mode="python",
    compact_routes=False,
    live_engine="auto",
    unsafe_shared_slot=None,
    expose_debug=False,
)
```

Markers: `with switch(subject):`, `case(*values, when=True)`, `case()` for default, and `fallthrough()`.

### Partial / specialize / hotpath

```text
partial(function=None, /, *args, **kwargs)

specialize(
    function=None, /, *,
    constants=None,
    types=None,
    policy="always",
    max_variants=4,
    dispatch="auto",
)

hotpath(
    function=None, /, *,
    threshold=64,
    max_variants=1,
    types=True,
    constants="auto",
    policy="speed",
    max_profiled_shapes=64,
    profile_budget=None,
    metrics=False,
    backend="auto",
)
```

### Inline

`inline_function()` and `inline_calls()` expose policy/binding, stack/fusion/data-flow selection, shared-region controls, and finite expansion/code-size limits. Use the defaults unless a measured workload and semantic contract justify changing them.

Registry helpers: `registered_inline_functions()`, `unregister_inline_function(func)`, and `clear_inline_registry()`.

### Goto

```text
enable_goto(func=None, /, *, mode="strict")
```

Markers: `label .name` and `goto .name`.

### Diagnostics / composition

```text
runtime_diagnostics(*, full=False)

optimize_extensions(
    func=None, /, *,
    switch=False,
    partial=False,
    inline=False,
    goto=False,
    specialize=False,
    hotpath=False,
)

verify_code(code, *, raise_on_error=True)
explain_extensions(function)
```

## 18. Compatibility imports

Preferred usage:

```python
import python_extensions as pe
```

Compatibility modules `pyswitch`, `inline_function`, `pygoto`, and `pyspecialize` remain available. New code should prefer the unified package.

## 19. Deployment checklist

Before deploying critical transformed code:

1. run the application suite on the exact CPython patch/build you deploy;
2. run `runtime_diagnostics(full=True)` in the deployment image;
3. verify critical transformed code and inspect transformation reports;
4. benchmark representative traffic, including decoration/import cost;
5. use guarded binding for replaceable inline targets;
6. keep switch portable/auto unless live mode is measured and its concurrency contract is proven;
7. keep goto strict;
8. keep expansion/profiling limits finite;
9. exercise relevant exceptions, tracing/coverage, threads/async, serialization, and shutdown behavior;
10. pin package/dependency versions and artifact hashes in reproducible deployments.

## 20. Avoid these patterns

- Do not use `fast` live mode merely because it sounds fastest.
- Do not force `policy="always"` globally.
- Do not use frozen binding for targets that are intentionally hot-reloaded unless snapshot behavior is desired.
- Do not treat guarded binding as synchronization.
- Do not freeze dependencies that are meant to remain dynamic.
- Do not raise expansion limits without measuring import/decorator and runtime costs.
- Do not use unsafe goto to silence an unexplained strict-mode failure.
- Do not depend on private implementation modules or synthetic local names.

For subsystem details, continue with [Architecture](ARCHITECTURE.md), [Compatibility](COMPATIBILITY.md), [Specialization](SPECIALIZATION.md), [Live switch](LIVE_SWITCH.md), and [Runtime diagnostics](RUNTIME_DIAGNOSTICS.md).
