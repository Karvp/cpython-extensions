# cpython-extensions / `python_extensions` 1.3.2 — Comprehensive Guide

`cpython-extensions` is a CPython 3.13 library that adds switch/live dispatch, specialization/partial evaluation, function inlining, and validated local goto while keeping ordinary Python syntax and callables at the boundary:

- **switch** — compiled multi-way dispatch with portable semantics-safe backends and optional live backends.
- **specialize / partial / hotpath** — static and guarded bytecode partial evaluation with bounded adaptive promotion.
- **inline** — direct-call bytecode inlining plus local/CFG/dataflow optimization.
- **goto** — explicit local jumps using `goto .name` / `label .name`, with strict control-flow validation by default.

The distribution name is **`cpython-extensions`**; the import package is **`python_extensions`**.

Version 1.3.0 adds bounded automatic runtime qualification and a cross-extension construction/profiling optimization pass while preserving the established 1.2.0 transformed hot paths. The semantic contracts described here are the supported 1.3.2 behavior; benchmark harnesses measure those contracts but do not redefine them.

## 1. Installation

```bash
py -3.13 -m pip install cpython-extensions
```

For a source checkout:

```bash
git clone https://github.com/Karvp/cpython-extensions.git
cd cpython-extensions
py -3.13 -m pip install -e ".[dev]"
py -3.13 -m pytest
```

The supported release line is CPython 3.13.x. Inline and specialization use `bytecode>=0.17,<0.18`. The optional `_livegate` C extension accelerates explicit live switch modes; portable switch and goto remain available without importing it.

## 2. Start with the safe production defaults

```python
from python_extensions import (
    switch, case, fallthrough, enable_switch,
    partial, specialize, hotpath,
    inline_function, inline_calls,
    enable_goto,
    optimize_extensions,
    explain_extensions, verify_code,
)
```

Recommended defaults:

| Feature | Production starting point | Why |
|---|---|---|
| switch | `@enable_switch` / `mode="auto"` | portable, thread/recursion safe; live mutation is not used unless explicitly requested |
| switch key semantics | `case_key_mode="python"` | matches ordinary Python dict equality/hash behavior |
| partial/specialize | explicit bindings/guards | keep frozen assumptions visible and retain generic fallback where required |
| hotpath | `policy="speed"`, bounded profiling | adapts only when static simplification justifies dispatch overhead |
| inline policy | `policy="speed"` | skips expansions that do not have a conservative static benefit |
| inline binding | `binding="frozen"` for immutable hot paths; `binding="guarded"` for mutable targets | choose speed/density versus dynamic rebinding fidelity explicitly |
| shared inline bodies | `shared_regions="auto"` | activates only for callees explicitly marked `shared_region=True` |
| goto | `mode="strict"` | rejects invalid jumps across exception-protection boundaries |
| composition | `switch -> partial -> inline -> goto -> specialize/hotpath` | this is the library's canonical verified order |

## 3. Switch: readable multi-way dispatch

### 3.1 Basic dispatch

```python
from python_extensions import switch, case, enable_switch

@enable_switch
def classify(token):
    with switch(token):
        if case("start", "run"):
            return "active"
        elif case("stop"):
            return "inactive"
        else:
            return "unknown"
```

The subject is evaluated once. Portable lowering preserves dictionary-style hashing/equality behavior and supports closures, generators, coroutines, async generators, guards, defaults, and fallthrough.

### 3.2 Typed keys

Ordinary Python considers `1`, `1.0`, and `True` equal as mapping keys. If that is not what your protocol wants, select exact-type identity:

```python
@enable_switch(case_key_mode="typed")
def decode(value):
    with switch(value):
        if case(1):
            return "int-one"
        elif case(1.0):
            return "float-one"
        elif case(True):
            return "true"
        else:
            return "other"
```

Use `case_key_mode="python"` when you want normal Python equality/hash semantics; use `"typed"` when type is part of the protocol.

### 3.3 Fallthrough

```python
from python_extensions import fallthrough

@enable_switch
def permissions(role):
    out = []
    with switch(role):
        if case("admin"):
            out.append("admin")
            fallthrough()
        elif case("staff"):
            out.append("staff")
            fallthrough()
        elif case("user"):
            out.append("user")
    return out
```

For large fallthrough-heavy functions, `compact_routes=True` trades some routing simplicity for code-size reduction. `compact_routes="auto"` uses a conservative density heuristic. The default `False` remains speed-first.

### 3.4 Choosing a switch backend

```python
@enable_switch(mode="auto")
def route(value): ...
```

- `auto`: recommended. Uses the portable compiler by default. If you explicitly set `live_threshold=N`, 1.3.0 first analyzes the portable plan; compact direct-value/expression-template/statement-template plans veto live mutation, while sufficiently large general plans may opt into isolated live dispatch.
- `portable`: force non-self-modifying lowering.
- `isolated`: cached live code object per thread/active depth; safer live mode.
- `per_call`: fresh live clone for each invocation.
- `thread_local`: one live clone per thread; not re-entry safe.
- `fast`: shared live code object; only for a proven single-active-call environment.

Prefer `auto`/`portable` for libraries, servers, async applications, recursive code, and code you do not fully control. Treat live modes as explicit low-level performance tools that require workload-specific validation.

### 3.5 Generated/notebook functions

The switch transformer normally retrieves source with `inspect`. Generated, frozen, REPL, or notebook functions may not have retrievable source. Supply it explicitly:

```python
source = '''\ndef generated(x):\n    with switch(x):\n        if case(1):\n            return "one"\n        else:\n            return "other"\n'''

@enable_switch(source=source)
def generated(x):
    ...
```

For production, define transformed functions in real modules whenever possible; source files give the best debugger, traceback, coverage, and deployment behavior.

### 3.6 Live engine selection and workload fit

Explicit live modes accept `live_engine="auto"`, `"native"`, or `"ctypes"`. `auto` runs the required CPython layout/write self-tests and prefers the optional fused C dispatcher; if the accelerator is unavailable it retains the historical ctypes engine. `native` requires the accelerator and fails explicitly.

The native dispatcher is strongest when one outer call performs many dispatches among many heterogeneous inline bodies, especially dense integer VM/parser workloads. Do **not** infer that live is universally faster from route count alone. Portable direct/expression/statement templates can be both smaller and faster for HTTP/RPC routing, sparse template-friendly protocols, and trivial direct-value switches.

See [`LIVE_SWITCH.md`](LIVE_SWITCH.md) for concurrency contracts, free-threaded restrictions, real-backend benchmark evidence, and server/async guidance.

## 4. Specialization and partial evaluation

### 4.1 Freeze configuration with `partial()`

```python
from python_extensions import partial

fast_parse = partial(parse, mode="fast")
```

`partial()` creates a transformed Python function rather than a wrapper. Bound parameters disappear from the effective signature, are re-created as locals in the transformed frame, and can expose safe constant/dead-branch simplification. Use this when the configuration is intentionally fixed when the transformed callable is created.

### 4.2 Declare guarded variants with `specialize()`

```python
from python_extensions import specialize

@specialize(constants={"mode": "fast"}, types={"value": int})
def convert(value, mode="safe"):
    ...
```

Exact-type and constant guards select a specialized bytecode variant; a guard miss executes the original generic function. `dispatch="auto"` prefers an in-code guard for supported explicit ordinary-function specializations and otherwise uses a wrapper. Bare `@specialize` creates an initially generic dispatcher whose `register_specialization(...)` method can add variants.

### 4.3 Discover runtime shapes with `hotpath()`

```python
from python_extensions import hotpath

@hotpath(threshold=64, max_variants=1, policy="speed")
def decode(value, mode):
    ...
```

Adaptive discovery is bounded by both `max_profiled_shapes` and a finite `profile_budget`. Megamorphic traffic cannot grow state forever. On eligible one-variant ordinary functions, `backend="auto"` can use CPython 3.13 `sys.monitoring` for warm-up and later install a verified in-frame dispatcher; wrapper fallback handles polymorphism, coroutines, metrics, tool-slot conflicts, and unsupported guard forms.

### 4.4 Semantic guard policy

The optimizer is deliberately conservative around operations that can execute user code. Shadowed `type`/`isinstance`, custom metaclass behavior, arbitrary equality, and unsupported object constants block unsafe folding. Float/complex constant guards preserve signed-zero/NaN-sensitive identities without using arbitrary user equality.

See [`SPECIALIZATION.md`](SPECIALIZATION.md) for the full contract, metrics, limitations, and adversarial qualification coverage.

## 5. Inline: remove calls without giving up control

### 5.1 Register a helper, transform a caller

```python
from python_extensions import inline_function, inline_calls

@inline_function(register_only=True)
def affine(x, scale=7, bias=3):
    return x * scale + bias

@inline_calls(policy="speed")
def hot_path(x):
    return affine(x) + affine(x + 1)
```

`register_only=True` makes the helper available to callers but does not rewrite the helper itself. `inline_calls` transforms registered direct calls found in the caller.

### 5.2 `policy="speed"` versus `policy="always"`

- `speed`: production default. Uses conservative static profitability checks and may leave a normal CALL in place.
- `always`: prioritize call elimination/code density experiments even when a runtime speed win is not proven.

Do not assume every inlined function is faster. Small calls can already be efficient on modern CPython, and guard/setup/code-cache costs matter.

### 5.3 Frozen versus guarded binding (introduced in 1.0.2)

#### Frozen binding

```python
@inline_calls(policy="speed", binding="frozen")
def stable_path(x):
    return affine(x)
```

`binding="frozen"` means the cloned inline implementation is intentionally a decoration-time snapshot where the call shape can be proven. This is the backward-compatible high-performance mode.

Use it when:

- helpers are internal implementation details;
- their global binding will not be monkey-patched;
- `__code__`, `__defaults__`, and `__kwdefaults__` will not be replaced after callers are decorated;
- class methods/descriptors used as inline targets are not dynamically replaced;
- maximum call-elimination benefit matters.

#### Guarded binding

```python
@inline_calls(policy="always", binding="guarded")
def dynamic_path(x):
    return affine(x)
```

`binding="guarded"` loads the callable exactly once, validates that it still represents the function state cloned into the caller, and takes the inline fast path only when the guard matches. Otherwise it deoptimizes to the ordinary CALL using that already-loaded callable.

It observes between-call changes including:

- global or closure rebinding;
- `function.__code__` replacement;
- positional-default tuple replacement;
- relevant keyword-only default replacement/mutation;
- staticmethod/classmethod/instance-method replacement;
- `functools.partial` argument/keyword mutation;
- callable-object `type(obj).__call__` replacement.

Mutable objects *inside* a default remain live when their identity is unchanged, matching the cloned constant object.

For a public library or plugin architecture where monkey-patching/reconfiguration is expected, prefer guarded binding. With `policy="speed"`, a trivial call may intentionally remain uninlined because the guard costs more than the expected benefit.


### 5.3.1 Guarded binding is semantic hardening, not a synchronization primitive

Guarded mode protects the *call decision* against stale decoration-time state. It is designed for changes that occur between calls. It does not make arbitrary concurrent mutation of a function, descriptor, partial, or its dependencies transactional. If one thread rewrites a target while another thread is executing that target, use the same application-level synchronization you would need for ordinary Python calls.

The guard deliberately uses identity/state checks instead of user equality. It also evaluates the callable lookup once per invocation, so a descriptor or namespace lookup is not repeated merely because the inline fast path deoptimizes.

`freeze_globals=True` and `freeze_closures=True` are explicit snapshot tools. Guarded binding validates the callable state that selects the cloned implementation, but it cannot make deliberately frozen *dependencies inside that implementation* dynamic again. If those dependencies need normal late binding, do not freeze them.

A practical matrix:

| Target lifecycle | Recommended binding | Notes |
|---|---|---|
| private helper never patched after import | `frozen` | maximum optimizer freedom |
| plugin/hot-reload target may be rebound | `guarded` | deopts when binding identity changes |
| same function object may receive new `__code__` | `guarded` | deopts on code mismatch |
| defaults/kw-only defaults may be reconfigured | `guarded` | validates only state relevant to the call shape |
| helper dependencies are intentionally frozen | `frozen` or guarded + explicit freeze | snapshot is intentional |
| target changes continuously under contention | ordinary CALL or external synchronization | guards are not a transaction protocol |

### 5.4 Defaults and argument semantics

The inliner supports positional-only, positional, keyword-only, variadic, defaults, and selected partial/bound-call shapes when it can preserve evaluation order and binding semantics. It deliberately fails closed for unsupported shapes.

A useful rule: **do not rewrite code merely to trick the inliner**. If a shape is left as CALL, treat that as a semantics safeguard unless profiling demonstrates a reason to restructure it.

### 5.5 Closures and foreign globals

By default, functions whose closure/global environment cannot be safely merged are rejected or left ordinary.

Explicit capture controls exist for controlled cases:

```python
@inline_function(register_only=True, freeze_closures=True)
def helper(x): ...

@inline_function(register_only=True, freeze_globals=True)
def helper_from_other_namespace(x): ...
```

These are snapshot semantics. Use them only when capture is intentional.

### 5.6 Shared inline regions for repeated large helpers

Repeatedly duplicating a large helper can increase decoration time and code size. Mark it shareable:

```python
@inline_function(register_only=True, shared_region=True)
def transform(x):
    x = x * 3 + 1
    x = x * 5 - 2
    return x

@inline_calls(
    policy="speed",
    shared_regions="auto",
    shared_min_calls=3,
)
def pipeline(a, b, c):
    x = transform(a)
    y = transform(b)
    z = transform(c)
    return x + y + z
```

Shared regions append one cloned body and route eligible call sites through frame-local continuations. This is the preferred technique for dozens/hundreds of repetitions of a non-trivial helper.

Eligibility is deliberately conservative. Statement-separated calls are easier to share than multiple calls buried in one compound expression. If sharing is rejected, the transformer falls back to duplicated inlining or ordinary CALL rather than weakening semantics.

### 5.7 Expansion safety limits

Inlining has hard limits:

- `max_expansions`
- `max_growth_factor`
- `max_code_bytes`

Tune them downward in build systems that process untrusted/generated code. Tune upward only after measuring decoration time, code size, import latency, and instruction-cache behavior.

## 6. Goto: structured low-level control flow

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

`mode="strict"` is the recommended default. It verifies synthetic jumps against the final CFG and rejects unsafe movement across CPython exception-table protection boundaries.

`mode="unsafe"` exists for controlled experiments. Do not use it as the default in application/library code.

Goto supports generator/coroutine suspension patterns when the resulting edge is valid, but it is still a low-level tool. Prefer ordinary loops/branches unless explicit labels make a state machine or generated control flow substantially clearer.

The source-level `goto .name` / `label .name` idea was inspired in part by [Entian's “goto for Python”](https://entrian.com/goto/). This project does not reuse that implementation: `cpython-extensions` performs its own CPython 3.13 lowering and applies strict CFG, exception-region, and final bytecode verification.

## 7. Compose extensions safely

Use the canonical pipeline rather than manually guessing decorator order:

```python
from python_extensions import optimize_extensions

@optimize_extensions(
    switch={"mode": "auto", "case_key_mode": "typed"},
    partial={"mode": "fast"},
    inline={"policy": "speed", "binding": "guarded"},
    goto={"mode": "strict"},
    specialize={"types": {"value": int}},
)
def execute(opcode, value):
    ...
```

The fixed order is:

1. switch — source-level lowering may rebuild code;
2. partial — frozen parameters expose constants/dead branches;
3. inline — merges registered callee bytecode into the simplified caller;
4. goto — resolves pseudo labels after static code growth;
5. specialize/hotpath — alternative guarded final dispatch layers;
6. final verifier — validates the resulting code object.

`specialize` and `hotpath` cannot both be enabled in one pipeline.

Bare `@optimize_extensions` is validation-only; it does not guess which transformations you wanted.

## 7.1 Runtime qualification before transformations

Importing the root package runs a bounded CPython 3.13 qualification before user decorators execute. It checks instruction alignment/wordcode, required opcodes, `CodeType.replace`, exception-table decoding, the shared CFG/stack verifier, a package-owned portable switch, and goto prerequisites. The probes do not call application functions.

Inspect the cached state:

```python
from python_extensions import runtime_diagnostics

print(runtime_diagnostics())
```

For deployment diagnostics or release qualification, request the full probe:

```python
print(runtime_diagnostics(full=True))
```

The full form additionally exercises live-switch layout/native support and the historically lazy inline/specialization subsystems. This may import `bytecode` and perform package-owned synthetic transformations, so it is intentionally not part of the minimal root-import path. Returned dictionaries are detached copies; success/failure state is cached once per process under a lock. See [`RUNTIME_DIAGNOSTICS.md`](RUNTIME_DIAGNOSTICS.md).

## 8. Inspect what happened

### Verify generated bytecode

```python
from python_extensions import verify_code

result = verify_code(my_function.__code__)
assert result.valid, result.errors
```

### Explain/report transformations

```python
from python_extensions import explain_extensions

print(explain_extensions(my_function))
```

Transformed functions also carry extension-specific metadata/reports. For inline-heavy tuning, inspect `function.__inline_stats__` rather than assuming a requested call was actually inlined.

Useful questions:

- How many calls were inlined versus skipped as unprofitable/unsupported?
- Did shared regions activate?
- Did constant/dataflow/stack optimizations fire?
- How did final code size compare with original code size?
- Which binding/policy/backend was recorded?

## 9. Registry lifecycle

```python
from python_extensions import (
    registered_inline_functions,
    unregister_inline_function,
    clear_inline_registry,
)
```

The registry uses weak-reference lifecycle cleanup and transactional registration. Still, tests/plugins that register helpers dynamically should explicitly unregister or clear their own registrations at lifecycle boundaries.

Avoid calling `clear_inline_registry()` from a generic per-test fixture in a large suite if other imported test modules rely on module-level registered helpers; clearing is process-global by design.

## 10. Production patterns

### Command router

```python
@enable_switch(case_key_mode="typed")
def dispatch(command):
    with switch(command.kind):
        if case("read"):
            return handle_read(command)
        elif case("write"):
            return handle_write(command)
        else:
            return handle_unknown(command)
```

Good fit: medium/large stable routing tables where readable case syntax matters.

### Numeric kernel with stable private helpers

```python
@inline_function(register_only=True)
def mix(x, y):
    return (x * 31) ^ y

@inline_calls(policy="speed", binding="frozen")
def kernel(values):
    total = 0
    for x, y in values:
        total += mix(x, y)
    return total
```

Good fit: private helpers whose implementation is immutable after module import.

### Plugin/hot-reload aware inline call

```python
@inline_function(register_only=True)
def policy(value, bias=1):
    return value + bias

@inline_calls(policy="speed", binding="guarded")
def apply_policy(value):
    return policy(value)
```

Good fit: applications where runtime patching/configuration can replace the target. If the helper is too trivial for the guard to pay off, `policy="speed"` leaves it as a normal call automatically.

### Parser/state machine

```python
@enable_goto(mode="strict")
def scan(data):
    i = 0
    label .next
    if i >= len(data):
        goto .done
    # state-machine work
    i += 1
    goto .next
    label .done
    return i
```

Good fit: generated parsers/interpreters where explicit CFG structure is useful and verified.

## 11. Performance methodology

Use a **three-level benchmark hierarchy**. Do not start with backend-vs-backend numbers.

### 11.1 First: normal Python vs extension support

The first question is whether enabling an extension improves a workload where its architecture is actually relevant. Version 1.3.0 therefore makes a **1,024-way source-level router** the headline primary benchmark instead of a tiny eight-way crossover case.

The router benchmark validates all 1,024 successful routes plus a miss, then measures the same deterministic uniform successful-hit traffic in three fresh CPython 3.13.5 processes:

| 1,024-way router | `if/elif` | `match` | `dict.get` | Extension | vs `if/elif` | vs `match` |
|---|---:|---:|---:|---:|---:|---:|
| Integer keys | 7624.5 ns | 8137.7 ns | **51.8 ns** | 57.0 ns | **133.7×** | **142.7×** |
| String keys | 4906.0 ns | 5180.2 ns | **61.8 ns** | 69.0 ns | **71.1×** | **75.1×** |

This is the intended switch story: large linear native chains grow with route depth; the extension lowers equivalent case-oriented source to dictionary-class dispatch. The `dict.get` column is an essential control. It shows that the extension is not 100× faster than every possible Python implementation—it is roughly within 10–12% of a hand-written hash-table lookup while avoiding a manually maintained handler/value table.

The same suite records about **1.33×** for a small frozen inline helper and **2.67×** for strict goto versus an explicit three-state Python dispatcher. For goto the naturally structured loop is also timed (1772.0 ns versus 1652.4 ns goto in the recorded sample) so users can see when ordinary structured control is already competitive.

Run the committed configuration:

```bash
python benchmarks/scripts/benchmark_primary_v130.py \
  --processes 3 --route-size 1024 \
  --target-dispatches 50000 --repeat 5 --warmup-batches 20 \
  --call-number 120000 --call-warmup 500 \
  --json benchmarks/results/BENCHMARK_PRIMARY_V130.json \
  --markdown benchmarks/results/BENCHMARK_PRIMARY_V130.md
```

Use the retained 2–1,024-route scaling matrix to locate the crossover for your own route count. The headline 100×-class results occur because 1,024-way `if/elif` and `match` are linear source-dispatch structures; they must not be generalized to Python's dictionary primitive or to tiny switches.

### 11.2 Second: choose between extension modes/backends

Only after the extension itself is useful should you compare its modes. The retained live-switch matrix compares identical-source portable, ctypes-live, and native-live functions across VM, parser, state-machine, HTTP/RPC, sparse protocol, event, server, threaded, async, and per-request controls.

On the committed CPython 3.13.5 host, dense integer VM/parser loops show the strongest native-live gains (up to about **2.47×** over portable at 2,048 random VM routes), while HTTP string routing is approximately tied and direct/template-friendly cases can favor portable. A 10-million-dispatch 1,024-route VM sample remains about **1.95×** faster native; a comparable HTTP loop remains essentially tied.

Use `benchmark_switch_live_dispatch_v121.py` for the identical-source live-vs-portable methodological control and the `benchmark_live_*_v122.py` drivers for the cross-task mode matrix.

### 11.3 Third: measure implementation/version overhead

The V130 optimization evidence asks a different question again: how much 1.3 reduced extension construction/profiling overhead relative to 1.2. It records roughly **1.15× goto**, **1.13× switch-auto**, **1.24× inline**, **1.07× partial**, **1.18× explicit specialize**, and **1.94× faster monomorphic hotpath profiling**. Root import is intentionally about **1.12×** slower because bounded runtime qualification now runs automatically.

Representative transformed steady-state `co_code` fingerprints are byte-identical across the measured 1.2/1.3 paths, so those version-to-version figures must not be presented as normal-Python-vs-extension runtime speedups.

### 11.4 Benchmarking your own application

Measure at least three costs separately:

1. **decoration/import cost** — source parsing, bytecode reconstruction, verification, optimization;
2. **runtime steady-state cost** — the transformed hot loop/call path;
3. **code-size/cache cost** — large duplicated bodies can hurt instruction-cache locality even when a microbenchmark is faster.

A minimal timing shape is:

```python
import timeit

baseline = timeit.repeat("baseline_fn(data)", globals=globals(), number=100_000, repeat=7)
optimized = timeit.repeat("optimized_fn(data)", globals=globals(), number=100_000, repeat=7)
```

For serious work, validate outputs before timing, use the same Python build, warm up first, interleave variants across fresh processes, report distributions rather than one best run, and include representative misses/errors—not only best-case hits. Do not optimize based solely on generated bytecode length.

The benchmark evidence identifiers `v110`, `v121`, `v122`, and `v130` are engineering artifact labels, not package versions. Reproduce measurements on your own target hardware before making application-specific latency claims.

## 12. Threading, async, recursion, and multiprocessing

- Portable switch is the default for shared/threaded/recursive/async code. Live mode is rejected on free-threaded CPython 3.13.
- Guarded inline calls add no registry lock to the runtime fast path; registration/decorating is synchronized separately.
- A transformed ordinary function can be called concurrently when its own Python logic is thread-safe.
- Explicit live switch modes have different re-entry/concurrency contracts; use `isolated` when you truly need live dispatch in concurrent environments. `fast` requires a proven single-active-call model.
- `hotpath()` profiling is bounded by shape count and a finite profiling budget; adaptive state does not grow without bound.
- Multiprocessing works like normal Python module import: build transformed functions at import time or import pre-transformed module definitions in workers. Ensure dynamically generated source is reproducible in each worker.

## 13. Debugging and failure modes

### Switch errors

Expect explicit errors for duplicate cases/defaults, malformed markers, unsupported runtime/source shapes, and invalid fallthrough. User `__hash__`/`__eq__` exceptions are not swallowed merely to force a default path.

### Inline errors

Common reasons a call remains ordinary or raises during decoration:

- recursive inline cycle;
- unsupported generator/coroutine/cell-variable callee shape;
- incompatible globals without `freeze_globals=True`;
- code-growth/expansion limit reached;
- an active exception context cannot safely contain the callee's own exception IR;
- guarded binding cannot validate the target without introducing user-visible extra lookup behavior;
- `policy="speed"` decides the expansion is not profitable.

### Goto errors

Strict mode rejects missing/duplicate labels, invalid stack edges, and cross-region exception semantics. Fix the control flow rather than switching to `unsafe` unless you are intentionally experimenting with raw behavior.

### Runtime qualification errors

A `RuntimeQualificationError` during `import python_extensions` means a core CPython assumption failed before any application transform was accepted. Do not bypass it. Record `python --version`, platform/build details, and the exception. If root import succeeds but a lazy subsystem is unavailable, use `runtime_diagnostics(full=True)` to distinguish a missing/unsupported `bytecode` dependency from live/native support.

## 14. Compatibility imports

The preferred API is:

```python
import python_extensions as pe
```

Compatibility modules `pyswitch`, `inline_function`, `pygoto`, and `pyspecialize` remain available for direct/older imports. New applications should prefer the unified package so composition/reporting/version behavior stays consistent.

## 15. Release checklist for applications using the package

Before deploying a transformed module:

1. Run your full unit/integration suite on the exact CPython 3.13 patch release you deploy.
2. Run `verify_code()` over critical transformed callables.
3. Benchmark representative runtime traffic and record decoration/import time.
4. Use `binding="guarded"` anywhere targets may be rebound, monkey-patched, hot-reloaded, or have defaults/code replaced.
5. Use `binding="frozen"` only where snapshot semantics are intentional.
6. Keep switch on `auto`/`portable` unless the real workload demonstrates a live benefit and its concurrency/re-entry contract is proven; do not use route count alone.
7. Keep goto on `strict`.
8. Mark large repeated inline helpers `shared_region=True` and confirm `calls_shared` in stats.
9. Keep expansion/code-size limits finite.
10. Exercise exceptions, tracing/coverage, threads/async, serialization, and shutdown paths relevant to your application.
11. Pin the package version and the supported `bytecode` dependency range in reproducible deployments.
12. Keep the wheel/sdist hashes used for production deployment.

## 16. Decision cheat sheet

If you want **readable multi-way dispatch**, start with `@enable_switch`.

If you want **to optimize a small stable private helper**, register it and use `@inline_calls(policy="speed", binding="frozen")`.

If the helper **can be patched/reconfigured after decoration**, use `binding="guarded"`.

If one non-trivial helper appears **many times**, add `shared_region=True` and keep `shared_regions="auto"`.

If you are building a **parser/interpreter/state machine** and labels materially simplify generated flow, use `@enable_goto(mode="strict")`.

If a function uses multiple extensions, use `@optimize_extensions(...)` instead of manual decorator ordering.

If a transformation is skipped, inspect the report/stats first. A conservative non-transform is normally preferable to an optimization that changes Python semantics.

## 17. Historical migration note: 1.0.1 to 1.0.2

1.0.2 is source-compatible with the normal 1.0.1 API. Existing callers continue to use `binding="frozen"` unless they opt in to guarded semantics, so upgrading does not silently add runtime target checks.

Recommended migration audit:

1. Search transformed callers for helpers that are monkey-patched, hot-reloaded, rebound in tests, configured through `__defaults__` / `__kwdefaults__`, or replaced on classes.
2. Change only those callers to `binding="guarded"`.
3. Keep `policy="speed"` first; inspect `__inline_stats__` to see whether guarded expansion remains profitable.
4. If a guarded site is intentionally tiny and remains an ordinary CALL, accept that result unless profiling shows a real reason to force `policy="always"`.
5. Re-run tests that mutate the helper *after* caller decoration. This is the scenario guarded mode specifically hardens.
6. Re-measure import/decorator time and hot-path runtime. Do not copy a microbenchmark decision across workloads.

No import rename is required: the distribution installed by pip is `cpython-extensions`, while code still imports `python_extensions`.

## 18. Public API reference

These signatures are the 1.3.0 production surface. Defaults shown here matter because several options deliberately select different semantic/performance contracts.

### Switch

```python
enable_switch(
    func=None, /, *,
    mode="auto",
    unsafe_shared_slot=None,
    source=None,
    live_threshold=None,
    portable_match_threshold=5,
    max_cached_depth=16,
    expose_debug=False,
    case_key_mode="python",
    compact_routes=False,
    live_engine="auto",
)
```

Marker API inside a transformed function: `with switch(subject):`, `case(*keys, when=...)`, `case()` for default, and `fallthrough()` for explicit continuation. Prefer `mode="auto"`, `case_key_mode="python"`, and `compact_routes=False` until a representative benchmark justifies another choice.

### Partial evaluation and specialization

```python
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

See [`SPECIALIZATION.md`](SPECIALIZATION.md) for exact guard/profiling semantics.

### Inline registration / transformation

```python
inline_function(
    func=None, *,
    register_only=False,
    freeze_closures=False,
    policy="speed",
    binding="frozen",
    stack_strategy="auto",
    fusion_strategy="auto",
    region_dataflow=True,
    freeze_globals=False,
    shared_region=False,
    shared_regions="auto",
    shared_min_calls=3,
    shared_min_body_instructions=12,
    max_expansions=10_000,
    max_growth_factor=256,
    max_code_bytes=16_777_216,
)

inline_calls(
    func=None, *,
    policy="speed",
    binding="frozen",
    stack_strategy="auto",
    fusion_strategy="auto",
    region_dataflow=True,
    shared_regions="auto",
    shared_min_calls=3,
    shared_min_body_instructions=12,
    max_expansions=10_000,
    max_growth_factor=256,
    max_code_bytes=16_777_216,
)
```

Registry helpers:

```text
registered_inline_functions() -> tuple[str, ...]
unregister_inline_function(func) -> bool
clear_inline_registry() -> None
```

Treat `fusion_strategy="aggressive"` as an explicit observability tradeoff: it may remove otherwise visible synthetic/local materialization that tracing or `f_locals`-sensitive tooling could observe. The normal strategies are preferable for general application code.

### Goto

```python
enable_goto(func=None, /, *, mode="strict")
```

Markers are `label .name` and `goto .name`. Keep strict mode unless the application intentionally accepts raw control-flow hazards.

### Runtime diagnostics

```python
runtime_diagnostics(*, full=False) -> dict[str, object]
```

Returns a detached snapshot of cached runtime qualification. `full=False` reports the automatic core/import state and any lazy features already qualified; `full=True` proactively runs the deeper live/inline/specialization probes. Core failure raises `RuntimeQualificationError` during package import.

### Composition, reports, and verification

```python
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
explain_extensions(function) -> str
```

Each transform argument to `optimize_extensions` is `False`, `True` where supported, or an option mapping. `partial` specifically accepts a mapping of frozen parameter values. `specialize` and `hotpath` are mutually exclusive. Example:

```python
@optimize_extensions(
    switch={"mode": "auto", "case_key_mode": "typed"},
    partial={"mode": "fast"},
    inline={"policy": "speed", "binding": "guarded"},
    goto={"mode": "strict"},
    specialize={"types": {"value": int}},
)
def execute(opcode, value):
    ...
```

## 19. Troubleshooting quick table

| Symptom | Likely reason | Preferred response |
|---|---|---|
| switch decorator cannot inspect source | REPL/stdin/generated function | define it in a module or pass exact `source=` |
| `1`, `1.0`, `True` collapse to one case | Python mapping equality | use `case_key_mode="typed"` when exact type is part of the key |
| inline target changed but caller uses old behavior | frozen snapshot semantics | use `binding="guarded"` before decorating caller |
| guarded `policy="speed"` reports no inline | guard cost exceeds conservative benefit | keep CALL, enlarge helper workload, or force `always` only after profiling |
| large caller is slow to decorate | many duplicated inline bodies | mark suitable helper `shared_region=True`, split generated functions, or reduce expansion limits |
| shared region did not activate | call shape/body below eligibility threshold | inspect stats; use statement-separated calls; do not weaken semantics merely to force sharing |
| cross-module helper is declined | global namespace cannot be merged safely | keep ordinary CALL or intentionally use `freeze_globals=True` with snapshot semantics |
| strict goto rejects a jump | stack/exception-region edge is unsafe | restructure control flow; do not paper over it with unsafe mode |
| optional bytecode dependency missing | inline/specialization subsystem requested without dependency | install `bytecode>=0.17,<0.18` / normal distribution dependencies |
| `live_engine="native"` unavailable | platform wheel/source build lacks `_livegate` or self-test failed | use `auto`/`ctypes`, install a wheel with the accelerator, or rebuild with a C compiler |
| hotpath never promotes | shape is not inferred/profitable or profiling budget ends first | inspect specialization stats; declare an explicit `specialize()` variant when appropriate |
| transformed behavior differs only under tracing/profiling | aggressive optimization changed observability | return to conservative fusion/stack settings and test with your instrumentation |

## 20. What not to do

- Do not use `fast` live switch mode in shared/reentrant code simply because its name sounds best.
- Do not choose `policy="always"` globally; forced inlining can increase runtime and import cost.
- Do not use frozen binding for targets your framework deliberately patches at runtime unless snapshot behavior is the goal.
- Do not assume guarded binding synchronizes concurrent mutation.
- Do not freeze globals/closures that are meant to stay dynamically configurable.
- Do not increase expansion/code-size limits without measuring import time and instruction-cache effects.
- Do not use unsafe goto to silence a strict-mode control-flow error you have not understood.
- Do not depend on private `python_extensions` implementation modules or synthetic local names; use the public API and reports.

