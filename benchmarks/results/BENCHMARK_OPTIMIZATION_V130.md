# cpython-extensions 1.3.0 optimization evidence

Evidence identifier **V130** corresponds to the 1.3.0 optimization/certification pass.
This is a **release-to-release implementation benchmark**, not the primary user-facing performance benchmark. Start with [`BENCHMARK_PRIMARY_V130.md`](BENCHMARK_PRIMARY_V130.md) for normal Python vs extension support, then use live-switch evidence for mode/backend selection.

It is not a claim that every microbenchmark universally improves. Measurements were
collected on CPython 3.13.5 with three fresh processes per implementation
for the construction/runtime matrix. The 1.2.0 baseline is the live pre-1.3 source.

## Construction cost

| Extension | 1.2.0 median | 1.3.0 median | 1.2 / 1.3 |
|---|---:|---:|---:|
| goto | 1.202 ms | 1.041 ms | 1.15× |
| switch auto | 2.545 ms | 2.247 ms | 1.13× |
| inline | 2.643 ms | 2.124 ms | 1.24× |
| partial | 1.128 ms | 1.053 ms | 1.07× |
| specialize | 3.253 ms | 2.748 ms | 1.18× |
| hotpath wrapper construction | 0.655 ms | 0.655 ms | 1.00× |

The adaptive hotpath **pre-promotion profiling loop** improved from approximately
1216.7 ns/call to 628.3 ns/call (**1.94×**).

Fresh root-package import increased from a median 11.73 ms to
13.14 ms (1.12×) because 1.3.0 performs bounded interpreter
qualification automatically. Expensive inline/specialization and destructive live
feature probes remain deferred to first use or `runtime_diagnostics(full=True)`.

## Steady-state interpretation

Representative transformed-code SHA-256 fingerprints are byte-for-byte identical
between 1.2.0 and 1.3.0 for goto, portable/native switch, inline, partial, explicit
specialization and promoted hotpath. Therefore small timing differences in the short
steady-state control below should be treated as host noise rather than generated-code
changes.

| Extension | 1.2.0 | 1.3.0 | ratio |
|---|---:|---:|---:|
| goto | 317.1 ns | 333.6 ns | 0.95× |
| switch portable | 92.8 ns | 102.5 ns | 0.91× |
| switch native | 94.1 ns | 98.1 ns | 0.96× |
| inline | 107.2 ns | 104.6 ns | 1.02× |
| partial | 102.5 ns | 98.1 ns | 1.04× |
| specialize | 144.8 ns | 123.9 ns | 1.17× |
| hotpath promoted | 158.5 ns | 153.7 ns | 1.03× |

## Methodology

- Construction measurements repeatedly create equivalent fresh transformed functions.
- Hotpath warm-up uses a threshold above the timed window so profiling remains active.
- Steady-state controls warm each function before timing.
- Native switch rows are included only when `_livegate` is built and passes its self-test.
- Semantic correctness is checked separately by the complete test and stress suites; this
  file is performance evidence, not a correctness substitute or universal guarantee.
