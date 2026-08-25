# Benchmarks

Current benchmark evidence release: **1.3.2**. The corrective 1.3.2 release changes metadata only, so the current performance evidence remains the immutable V130 data recorded for 1.3.0.

This directory contains reproducible performance drivers and versioned result artifacts used to support public performance claims. Correctness, differential, verifier, and stress harnesses remain under `tests/`; benchmark results are evidence, not correctness gates.

Internal script/result suffixes such as `v110`, `v121`, `v122`, and `v130` are **engineering evidence identifiers**, not package versions. They remain stable so historical evidence can be reproduced without renaming artifacts after a release decision.

## Layout

- `scripts/` — executable benchmark drivers and isolated worker processes.
- `results/` — committed JSON/CSV/Markdown/text evidence retained for qualification and historical comparison.

Treat recorded result files as immutable evidence. New qualification passes should write new versioned result files instead of overwriting earlier measurements.

## Benchmark policy

Every performance claim should satisfy the following rules:

1. validate transformed and reference results before timing;
2. record the exact Python build/platform;
3. warm the generated functions before measurement;
4. use multiple samples and, for sensitive live measurements, multiple fresh interpreter processes;
5. record the actual compiler/backend plan so a benchmark cannot silently become a different optimization;
6. include negative/control workloads where the architecture is expected to lose or tie;
7. preserve raw machine-readable results alongside summaries;
8. distinguish dispatch-core cost from whole-workload cost;
9. do not generalize a direct-value/table result to heterogeneous live dispatch, or vice versa;
10. do not keep a source optimization solely because it improves one microbenchmark while regressing the broader certified matrix;
11. present normal-Python-vs-extension evidence before mode/backend or version-to-version speedups in user-facing summaries.

## Benchmark hierarchy

Read the evidence in this order:

1. **Normal Python vs extension support** — the adoption question: does enabling an extension improve the representative workload?
2. **Extension modes/backends** — once the extension helps, which supported plan is appropriate for that workload?
3. **Release-to-release implementation improvements** — construction, profiling, and import-cost changes between package versions.

Mode-vs-mode numbers must not be presented as if they were normal-Python-vs-extension speedups.

## Primary benchmark: normal Python vs extension support (V130)

Current 1.3.0 primary evidence:

- `scripts/benchmark_primary_v130.py`
- `results/BENCHMARK_PRIMARY_V130.json`
- `results/BENCHMARK_PRIMARY_V130.md`

The primary driver is designed around **intended workloads rather than tiny crossover cases**. Its headline is a 1,024-way source-level router where table-backed lowering should matter. It exhaustively validates all routes and a miss before timing, uses deterministic uniform successful-hit traffic, retains a bound `dict.get` fairness control, and aggregates repeated measurements across **three fresh CPython 3.13.5 processes**.

| 1,024-way router | `if/elif` | `match` | `dict.get` control | Extension | vs `if/elif` | vs `match` |
|---|---:|---:|---:|---:|---:|---:|
| Integer keys | 7624.5 ns | 8137.7 ns | **51.8 ns** | 57.0 ns | **133.7×** | **142.7×** |
| String keys | 4906.0 ns | 5180.2 ns | **61.8 ns** | 69.0 ns | **71.1×** | **75.1×** |

The large speedups are intentionally described as gains over **linear source-level dispatch**. The dictionary control shows the architectural destination: the extension is within roughly 10–12% of a hand-written bound dictionary lookup on the recorded host while preserving switch/case source structure, verification, and transformation reporting.

Executable bytecode remains bounded for this direct-value plan:

| 1,024-way keys | `if/elif` | `match` | `dict.get` wrapper | Extension |
|---|---:|---:|---:|---:|
| Integer | 17,420 B | 19,466 B | 20 B | **74 B** |
| String | 17,928 B | 19,974 B | 20 B | **74 B** |

Those are `co_code` sizes, not total memory: the extension and dictionary keep route data in separate objects.

The same primary suite also reruns other extension families on intended workloads:

| Scenario | Normal Python | With extension | Speedup | Control |
|---|---:|---:|---:|---:|
| Frozen helper / inline | 59.9 ns | **46.1 ns** | **1.33×** | — |
| Explicit three-state FSM / goto | 4333.0 ns | **1652.4 ns** | **2.67×** | structured loop 1772.0 ns |

Goto uses the explicit/generated state machine it is intended to simplify and accelerate; the naturally structured reference remains visible so the benchmark does not imply goto should replace clean structured control flow.

Reproduce the committed intensity:

```bash
python benchmarks/scripts/benchmark_primary_v130.py \
  --processes 3 --route-size 1024 \
  --target-dispatches 50000 --repeat 5 --warmup-batches 20 \
  --call-number 120000 --call-warmup 500 \
  --json benchmarks/results/BENCHMARK_PRIMARY_V130.json \
  --markdown benchmarks/results/BENCHMARK_PRIMARY_V130.md
```

## Normal-Python scaling control: portable switch vs native dispatch

`benchmark_switch_scaling_v110.py` answers a different question: how portable direct-value routing scales relative to linear native Python dispatch forms.

It generates equivalent routers implemented as:

- `if/elif`;
- `match`;
- a minimal bound `dict.get`;
- `@enable_switch(mode="portable")`.

The default matrix covers **2 through 1,024 integer and string routes**. The result demonstrates bounded executable dispatch shape for table-friendly portable plans while `if/elif`/`match` code grows with route count. Keep this evidence separate from live heterogeneous routing.

Reproduce:

```bash
python benchmarks/scripts/benchmark_switch_scaling_v110.py \
  --target-dispatches 100000 --repeat 7 --warmup-batches 50 \
  --json benchmarks/results/BENCHMARK_SWITCH_SCALING_V110.json
```

## Mode/backend comparison: 1.2.0 extensive live workload matrix

The retained mode/backend evidence is:

- `scripts/benchmark_live_workloads_v122.py`
- `scripts/benchmark_live_server_modes_v122.py`
- `scripts/benchmark_live_server_per_request_v122.py`
- `results/BENCHMARK_LIVE_EXTENSIVE_V122.md`
- `results/BENCHMARK_LIVE_EXTENSIVE_V122.json`
- `results/BENCHMARK_LIVE_EXTENSIVE_V122.csv`

The consolidated matrix compares real transformed:

```text
portable
fast + ctypes live engine
fast + native fused live engine
```

across dense VM/interpreter dispatch, integer parser/token routing, state machines, mixed event dispatch, sparse protocol IDs, HTTP/RPC string routing, heavy server bodies, direct/minimal controls, threaded safe modes, coroutine isolation, and one-router-call-per-request server behavior.

The broad matrix contains **30 workload/size/traffic configurations**, three fresh processes per configuration, and **202,798,080 timed dispatches** excluding warmups and correctness checks. Additional 5–10 million-dispatch sustained-loop runs directly test the extensive in-frame looping workload that motivates live self-modification.

### Representative results

On the committed CPython 3.13.5 Linux x86-64 host:

| Workload | Routes / pattern | Portable | ctypes live | native live | Native vs portable |
|---|---|---:|---:|---:|---:|
| VM dense | 64 / random | 250.4 ns | 209.6 ns | **147.4 ns** | **1.70×** |
| VM dense | 1,024 / skewed | 330.6 | 212.9 | **160.5** | **2.06×** |
| VM dense | 2,048 / random | 393.3 | 212.6 | **159.2** | **2.47×** |
| Parser integer | 256 / skewed | 289.0 | 203.2 | **156.5** | **1.85×** |
| State machine | 128 / random | 152.9 | 169.9 | **121.1** | **1.26×** |
| HTTP string | 64 / random | 230.7 | 247.5 | 230.0 | ~1.00× |
| Sparse protocol | 256 / random | **237.1** | 295.7 | 242.2 | 0.98× |
| Heavy server | 256 / random | **406.3** | 443.3 | 427.6 | 0.95× |
| Direct/minimal | 256 / random | **49.7** | 83.2 | 62.2 | 0.80× |

A 1,024-route VM sample with **10,000,384 internal dispatches per timed sample** records approximately 329.4 ns portable, 222.5 ns ctypes, and 169.0 ns native. A comparable 10-million-dispatch 64-route HTTP loop remains effectively tied at about 228.9 ns portable versus 231.2 ns native.

The evidence therefore supports **workload classification**, not a universal live-speedup claim. See [`../docs/LIVE_SWITCH.md`](../docs/LIVE_SWITCH.md).

### Server controls

The per-request benchmark explicitly measures the architecture's weak case: one router function call per request. At 64 string routes the committed sample is approximately:

```text
portable                  135.9 ns/request
shared fast native        141.0 ns/request
thread_local native       246.2 ns/request
```

This is why ordinary HTTP/RPC routing should normally remain portable even when the server itself is busy.

## Mode/backend methodology control: real live vs portable (`v121` evidence)

`benchmark_switch_live_dispatch_v121.py` was added after an earlier benchmark-design incident. The old comparison performed one Python call per switch and emphasized direct-value cases, which strongly favored portable table lookup and did not exercise live mode's intended repeated in-frame architecture.

The corrective driver therefore:

- compiles `mode="portable"` and `mode="fast"` from the **exact same source**;
- keeps repeated dispatches inside one outer function invocation;
- asserts that portable selected the expected general/balanced plan rather than direct/template specialization;
- asserts that fast selected the real CPython 3.13 live-inline plan;
- verifies live gate count and correctness before timing;
- exercises sequential, alternating, deterministic-random, and 90/10-skewed traffic;
- aggregates isolated-process medians.

It also exposed a real compiler bug: large/multi-site functions can require `EXTENDED_ARG` before gate marker operands. The live locator was repaired to locate and bind from the prefix start, with regression tests for >255 constants and >255 locals.

The incident and resolution are retained under `results/SWITCH_LIVE_BENCHMARK_INCIDENT_RESOLUTION_V121.md` and `results/BENCHMARK_SWITCH_LIVE_DISPATCH_V121.json`.

## Release-to-release improvement: 1.3.0 transformation/profiling evidence

Current 1.3.0 optimization evidence:

- `scripts/benchmark_optimization_v130.py`
- `results/BENCHMARK_OPTIMIZATION_V130.json`
- `results/BENCHMARK_OPTIMIZATION_V130.md`

The V130 pass deliberately separates **construction/profiling overhead** from **steady-state transformed execution**. It compares the live 1.2.0 source baseline with the 1.3.0 candidate in fresh processes and records medians for goto, switch-auto, inline, partial, specialize, hotpath construction, monomorphic hotpath warm-up, and representative steady-state calls.

On the certified CPython 3.13.5 host, construction improved by approximately 1.15× goto, 1.13× switch-auto, 1.24× inline, 1.07× partial, and 1.18× explicit specialize. Hotpath wrapper construction is effectively unchanged, while monomorphic pre-promotion profiling improved from about 1216.7 ns/call to 628.3 ns/call (1.94×).

The benchmark also records fresh root-import cost (11.73 ms → 13.14 ms in this sample) because 1.3.0 intentionally performs bounded automatic runtime qualification. Representative steady-state `co_code` fingerprints are byte-for-byte identical between 1.2.0 and 1.3.0 for the measured transformed paths; therefore small short-run steady timing movements are treated as measurement noise rather than advertised as generated-code wins.

## Inline and goto intended-workload benchmark

`benchmark_extension_benefits_v110.py` compares:

- an ordinary small helper call with the same helper after frozen inlining;
- an explicit three-state dispatch loop with strict goto;
- a naturally structured reference for the same state-machine work.

Run:

```bash
python benchmarks/scripts/benchmark_extension_benefits_v110.py \
  --json benchmarks/results/BENCHMARK_EXTENSION_BENEFITS_V110.json
```

The structured-loop control remains important: goto is not claimed to be faster than Python source that is already naturally expressed as a loop.

## Specialization benchmark and stress evidence

`benchmark_specialization_v120.py` measures explicit/automatic specialization cases. Correctness qualification lives under `tests/`, including:

- `test_specialization_v120.py`;
- `harness_specialization_v120.py`;
- `harness_specialization_v121_adversarial.py`.

The adversarial harness focuses on semantic boundaries rather than only throughput: call binding, invalid calls, variadics, signed zero/NaN/complex constants, side-effecting objects, concurrency/promotion, bounded megamorphic profiles, recursion/closures, tracing, descriptors, async behavior, monitoring lifecycle, and weak-reference cleanup.

## Interpreting results

Timing values depend on CPU, operating system, CPython patch/build, adaptive-specialization state, key type, traffic distribution, route-body shape, cache state, and system load. Compare results produced by the same driver/methodology. Do not compare unrelated nanosecond figures as if they were equivalent.

For live work in particular, report both:

- **dispatch-only or dispatch-dominant cost**, which exposes routing architecture;
- **whole-workload cost**, which shows whether routing is important enough to matter.

Also report compile/decorator cost and generated code size when a transformation substantially changes either.

## Contribution guidance

Do not add fixture-specific shortcuts, benchmark-only semantics, or special cases whose sole purpose is to improve committed numbers. Optimizations must be general-purpose and preserve the documented semantic contract. Pair performance work with focused correctness, structural regressions, and the broadest workload matrix relevant to the changed mechanism.
