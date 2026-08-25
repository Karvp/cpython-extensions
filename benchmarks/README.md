# Benchmarks

Current benchmark evidence release: **1.3.3**. Version 1.3.3 changes documentation only; performance evidence remains the retained 1.3.0/V130 and 1.2.0/V122 data. The published 1.3.2 release changed release metadata without changing runtime behavior.

Benchmark files are evidence, not correctness gates. Semantic and stress validation lives under `tests/`.

Engineering suffixes such as `v110`, `v121`, `v122`, and `v130` identify evidence generations; they are not package versions.

## Layout

- `scripts/` — reproducible benchmark drivers and isolated workers.
- `results/` — retained JSON/CSV/Markdown/text results.

Do not overwrite historical result files. New qualification passes should create new evidence identifiers.

## Benchmark policy

For public performance claims:

1. validate reference and transformed results before timing;
2. record the exact Python build, OS, architecture, and selected transformation plan/backend;
3. warm generated functions before measurement;
4. use multiple samples and fresh processes for sensitive comparisons;
5. keep workloads/traffic deterministic or record their generation seed;
6. include a relevant control, including workloads expected to tie or lose;
7. keep machine-readable results beside summaries;
8. separate decoration/import cost from steady-state runtime;
9. distinguish whole-workload cost from dispatch-core cost;
10. do not generalize one source shape or backend to unrelated workloads.

## Benchmark hierarchy

Use evidence in this order:

1. **Normal Python vs extension support** — is the extension useful for the representative workload?
2. **Extension modes/backends** — if useful, which implementation fits the workload?
3. **Release-to-release implementation overhead** — how did construction, import, or profiling cost change?

Mode-vs-mode speedups must not be presented as the adoption benefit of the extension itself.

## Primary benchmark: normal Python vs extension support (V130)

Files:

- `scripts/benchmark_primary_v130.py`
- `results/BENCHMARK_PRIMARY_V130.json`
- `results/BENCHMARK_PRIMARY_V130.md`

The headline workload is a 1,024-way source-level router. The driver validates every route and a miss, then times deterministic uniform successful-hit traffic across three fresh CPython 3.13.5 processes. A bound `dict.get` implementation is retained as the fairness control.

| 1,024-way router | `if/elif` | `match` | `dict.get` | Extension | vs `if/elif` | vs `match` |
|---|---:|---:|---:|---:|---:|---:|
| Integer keys | 7624.5 ns | 8137.7 ns | **51.8 ns** | 57.0 ns | **133.7×** | **142.7×** |
| String keys | 4906.0 ns | 5180.2 ns | **61.8 ns** | 69.0 ns | **71.1×** | **75.1×** |

Interpretation: the extension replaces large linear source dispatch with dictionary-class routing. The large speedups are relative to `if/elif`/`match`, not to Python's hash-table primitive. On this host the extension remains roughly 10–12% above the hand-written bound dictionary control.

The same suite includes intended-workload controls for other families:

| Scenario | Normal Python | Extension | Result | Fairness control |
|---|---:|---:|---:|---:|
| frozen helper / inline | 59.9 ns | **46.1 ns** | **1.33×** | — |
| explicit three-state dispatcher / goto | 4333.0 ns | **1652.4 ns** | **2.67×** | structured loop 1772.0 ns |

The structured-loop control is retained because goto should not be advertised as a replacement for clear ordinary loops.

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

`benchmark_switch_scaling_v110.py` compares equivalent `if/elif`, `match`, bound `dict.get`, and portable switch routers from 2 through 1,024 routes. It is useful for locating crossover behavior and verifying bounded direct-value executable shape.

```bash
python benchmarks/scripts/benchmark_switch_scaling_v110.py \
  --target-dispatches 100000 --repeat 7 --warmup-batches 50 \
  --json benchmarks/results/BENCHMARK_SWITCH_SCALING_V110.json
```

## Mode/backend comparison: 1.2.0 extensive live workload matrix

Canonical files:

- `scripts/benchmark_live_workloads_v122.py`
- `scripts/benchmark_live_server_modes_v122.py`
- `scripts/benchmark_live_server_per_request_v122.py`
- `results/BENCHMARK_LIVE_EXTENSIVE_V122.{json,csv,md}`

The matrix compares identical-source portable, ctypes-live, and native-live implementations across VM/parser/state-machine, HTTP/RPC, sparse protocol, event, server, threaded, async, and per-request controls. The broad retained matrix contains 30 workload/size/traffic configurations and 202,798,080 timed dispatches excluding warmups/correctness checks.

Representative recorded results:

| Workload | Routes / traffic | Portable | Native live | Native vs portable |
|---|---|---:|---:|---:|
| dense VM | 64 / random | 250.4 ns | **147.4 ns** | **1.70×** |
| dense VM | 1,024 / skewed | 330.6 ns | **160.5 ns** | **2.06×** |
| dense VM | 2,048 / random | 393.3 ns | **159.2 ns** | **2.47×** |
| integer parser | 256 / skewed | 289.0 ns | **156.5 ns** | **1.85×** |
| HTTP string | 64 / random | 230.7 ns | 230.0 ns | ~1.00× |
| direct/minimal | 256 / random | **49.7 ns** | 62.2 ns | 0.80× |

The intended conclusion is workload classification: repeated heterogeneous in-frame VM/parser routing can favor live mode; direct/template and one-call-per-request routing can favor portable mode. See [Live switch](../docs/LIVE_SWITCH.md).

## Mode/backend methodology control: real live vs portable (`v121` evidence)

`benchmark_switch_live_dispatch_v121.py` ensures portable and live implementations are compiled from the same source, verifies the selected plans/gates, validates correctness, and times repeated dispatches inside one outer function invocation. It exists to prevent accidental comparison of different source architectures.

The retained `SWITCH_LIVE_BENCHMARK_INCIDENT_RESOLUTION_V121.md` documents the historical benchmark-design correction and the associated `EXTENDED_ARG` gate-locator fix. It is evidence history, not required reading for normal users.

## Release-to-release improvement: 1.3.0 transformation/profiling evidence

Files:

- `scripts/benchmark_optimization_v130.py`
- `results/BENCHMARK_OPTIMIZATION_V130.json`
- `results/BENCHMARK_OPTIMIZATION_V130.md`

This benchmark compares the 1.2.0 baseline with 1.3.0 construction/profiling paths. Recorded median improvements are approximately:

- goto construction: **1.15×**;
- switch-auto construction: **1.13×**;
- inline construction: **1.24×**;
- partial construction: **1.07×**;
- explicit specialize construction: **1.18×**;
- monomorphic hotpath profiling: **1.94×**.

Fresh root import increased from 11.73 ms to 13.14 ms in the retained sample because 1.3.0 intentionally added bounded automatic runtime qualification. Representative steady-state transformed `co_code` fingerprints are byte-identical across the measured 1.2/1.3 paths, so this evidence is not presented as a generated-code runtime speedup.

## Inline and goto intended-workload benchmark

`benchmark_extension_benefits_v110.py` provides focused inline/goto adoption controls. It complements, rather than replaces, the primary V130 suite.

## Specialization benchmark and stress evidence

Specialization benchmarks separate variant construction, dispatch, adaptive profiling, and promoted steady state. Stress tests for guard semantics and bounded adaptive state remain under `tests/` and should be used for correctness qualification rather than as performance claims.

## Interpreting results

Recorded timings are host-specific. CPU, OS, CPython patch/build, route shape, key type, traffic distribution, cache state, instrumentation, and surrounding work all matter.

Use the repository results to understand architecture and reproduce methodology. Re-measure on the actual deployment workload before selecting a backend or policy.

## Contribution guidance

A performance patch should include the smallest benchmark that demonstrates the target mechanism plus the broader workload/control matrix needed to show that the change is general. If an optimization wins one microbenchmark but regresses representative workloads or semantics, it is not ready for adoption.
