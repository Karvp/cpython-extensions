# Primary benchmark: normal Python vs extension support (V130)

The headline benchmark is deliberately a **1,024-way source-level router**. This is an intended workload for `switch`: ordinary `if/elif` and literal `match` chains scale linearly with route depth, while the extension lowers the same case-oriented source shape to table-backed dispatch. A bound `dict.get` control is shown beside them to make clear that the extension is providing **dictionary-class dispatch while preserving switch/case source structure**, not claiming that Python has no O(1) lookup primitive.

- Package: `1.3.0`
- Python: `3.13.5 (main, Jul 15 2026, 20:25:40) [GCC 14.2.0]`
- Platform: `Linux-6.18.35-x86_64-with-glibc2.41`
- Fresh processes: **3**
- Repeats per process: **5**
- Router traffic: uniform successful hits over all 1,024 routes in deterministic scrambled order; misses are exhaustively validated but excluded from timing.

## Headline: 1,024-way routing

| Keys | `if/elif` | `match` | `dict.get` control | Extension switch | vs `if/elif` | vs `match` | vs `dict.get` |
|---|---:|---:|---:|---:|---:|---:|---:|
| int | 7624.5 ns | 8137.7 ns | 51.8 ns | **57.0 ns** | **133.7×** | **142.7×** | 1.10× cost |
| str | 4906.0 ns | 5180.2 ns | 61.8 ns | **69.0 ns** | **71.1×** | **75.1×** | 1.12× cost |

The large speedups are against **linear source-level dispatch**. The `dict.get` column is the fairness control: on this host the extension is within a few percent of a hand-built dictionary lookup while keeping declarative case syntax and extension verification/reporting.

Executable `co_code` size also remains bounded for the extension's direct-value plan. This is executable bytecode size, **not total object/table memory**:

| Keys | `if/elif` bytecode | `match` bytecode | `dict.get` wrapper | Extension bytecode |
|---|---:|---:|---:|---:|
| int | 17,420 B | 19,466 B | 20 B | **74 B** |
| str | 17,928 B | 19,974 B | 20 B | **74 B** |

## Other extension families

| Scenario | Normal Python | With extension | Speedup | Control |
|---|---:|---:|---:|---:|
| Frozen small helper / inline | 59.9 ns | **46.1 ns** | **1.33×** | — |
| Three-state explicit FSM / goto | 4333.0 ns | **1652.4 ns** | **2.67×** | structured loop 1772.0 ns |

The goto comparison uses the workload it is designed for: explicit/generated state-machine control flow. The naturally structured loop is retained as a control and may be as fast as or faster than goto when the algorithm can already be expressed cleanly without explicit states.

## Interpretation

This primary suite answers the adoption question with workloads that actually exercise the extensions' strengths. It does **not** manufacture gains by timing misses, excluding faster Python controls, or comparing different results. Every route and miss is verified before timing, the same successful traffic is used by every router, and results are aggregated from fresh processes.

After this primary comparison, use `BENCHMARK_LIVE_EXTENSIVE_V122` for portable/ctypes/native mode selection and `BENCHMARK_OPTIMIZATION_V130` for 1.2→1.3 construction/profiling improvements.

Timing depends on CPU, OS, CPython build, adaptive state, cache state, and system load. Compare results from the same driver and methodology.
