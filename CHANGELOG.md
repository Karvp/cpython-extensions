# Changelog

This changelog records supported public releases. Internal benchmark/checkpoint labels remain in benchmark filenames when they are needed to preserve historical evidence, but they are not release versions.

## 1.3.2 — 2026-08-25

Corrective release-metadata revision. Runtime code and the certified V130 behavior are unchanged from 1.3.0.

- Advanced the package/source release version to 1.3.2 after the remote `v1.3.1` tag was rejected by the release workflow because the tagged source still declared package version 1.3.0.
- Synchronized current-release documentation, citation metadata, issue templates, repository metadata, and release instructions with 1.3.2.
- Preserved the 1.3.0 benchmark and certification artifacts as immutable historical evidence rather than relabeling measurements that were not rerun for this metadata-only patch.
- No `v1.3.1` GitHub Release or PyPI artifact was produced by the failed workflow.

## 1.3.0 — 2026-08-25

Optimization, runtime-qualification, and licensing release for CPython 3.13. The release keeps the established transformed hot paths semantics-preserving while reducing decorator/profiling overhead and making deployment assumptions observable before application transformations run.

### Automatic runtime qualification

- Added bounded package-owned runtime self-tests during `import python_extensions` for CPython 3.13 wordcode/alignment, required opcodes, `CodeType.replace`, exception-table decoding, the shared verifier, portable switch execution, and goto prerequisites.
- Added public `runtime_diagnostics()`; `full=True` additionally qualifies live-switch layout/native acceleration and historically lazy inline/specialization dependencies and probes.
- Cached successful and failed qualification per process with detached diagnostics; cached failures store only type/message metadata so traceback frames are not retained.
- Kept free-threaded behavior fail-closed: live mutation/native import remains unsupported while portable paths can still qualify.
- Added concurrency, cache-bound, weak-retention, failure-cache, and no-application-code-execution regressions.

### General optimization pass

- Added an identity/weakref bounded verifier cache and reused verified results in transformation reports, removing duplicate CFG/stack analysis across composed transformations.
- Reused parsed exception-table entries across strict goto validation/proof and reduced repeated signature analysis in `partial()`.
- Added cheap inline code-shape guards that skip loop-only/local-slot/exception decoding passes when they cannot contribute.
- Reworked monomorphic hotpath profiling around scalar current-shape counters and direct one-constant/one-type paths, reducing pre-promotion profiling overhead by about **1.94×** in the committed V130 evidence.
- Made `switch(mode="auto", live_threshold=...)` plan-aware: direct-value, expression-template, and statement-template portable plans veto live mutation even when the explicit threshold is exceeded; the analyzed portable plan is reused when portable wins.
- Rejected a more aggressive switch source-location shortcut after structural tests showed it changed CPython CFG shape and disabled an existing stack-payload optimization.

### Qualification and evidence

- Added `BENCHMARK_PRIMARY_V130.{json,md}` and `benchmark_primary_v130.py` as the **first user-facing benchmark**, using intended workloads and three fresh processes rather than tiny crossover cases.
- Made a **1,024-way source-level router** the headline adoption benchmark. On the certified host, integer routing records about **133.7× over `if/elif` and 142.7× over `match`**; string routing records about **71.1× / 75.1×**. A bound `dict.get` control stays beside the headline and shows the extension is within roughly 10–12% of hand-written hash-table dispatch.
- The same primary suite records about **1.33×** for a frozen helper vs ordinary call and **2.67×** for strict goto vs an explicit three-state Python dispatcher, while retaining a naturally structured loop control.
- Kept the retained V110 portable-switch scaling evidence next in the hierarchy to show crossover behavior from small route counts through 1,024 cases.
- Kept V122 portable/ctypes/native live results as the **secondary mode/backend comparison**, not as the headline extension-adoption benchmark.
- Added `BENCHMARK_OPTIMIZATION_V130.{json,md}` as the third-level 1.2→1.3 implementation comparison, separating construction/profiling costs from steady-state code.
- Recorded construction improvements of roughly **1.15× goto**, **1.13× switch-auto**, **1.24× inline**, **1.07× partial**, and **1.18× explicit specialize** on the certified CPython 3.13.5 host, plus about **1.94× faster** active monomorphic hotpath profiling.
- Confirmed representative steady-state transformed `co_code` fingerprints are byte-identical between 1.2.0 and 1.3.0 for goto, portable/native switch, inline, partial, explicit specialize, and promoted hotpath.
- Retained the full **8,316,000-call** specialization adversarial harness and **1,239,100-call** live-switch compatibility harness as release gates.

### Licensing and documentation

- Relicensed the current source and 1.3.0 release under **GPL-3.0-only**. Releases previously distributed under MPL-2.0 retain their historical license grants.
- Added dedicated runtime-qualification documentation and synchronized architecture, compatibility, comprehensive guide, security, contributor, benchmark, repository metadata, and release guidance with the 1.3.0 behavior.

## 1.2.0 — 2026-08-22

Feature and architecture release for CPython 3.13. It adds guarded specialization/partial evaluation and renovates the explicit live switch backend with an optional fused native C dispatcher. Portable switch remains the production default.

### Specialization and partial evaluation

- Added `partial()` for transformed-function partial evaluation with frozen parameters removed from the effective signature and safe constant/dead-branch simplification.
- Added `specialize()` for guarded constant and exact-type variants with guaranteed generic fallback, bounded variant counts, and inline/wrapper dispatch selection.
- Added `hotpath()` for bounded adaptive argument-shape discovery with finite profiling budgets, shape eviction, profitability policy, optional metrics, and a CPython 3.13 `sys.monitoring` warm-up backend where eligible.
- Added canonical float/complex constant guards that preserve signed-zero/NaN-sensitive identity behavior without executing arbitrary user equality.
- Added `pyspecialize` compatibility import and extended `optimize_extensions()` to the canonical `switch -> partial -> inline -> goto -> specialize/hotpath` order.

### Native live switch renovation

- Added optional `python_extensions._livegate` C accelerator and `live_engine="auto" | "native" | "ctypes"`.
- Fused route lookup and live jump-gate mutation into one bound C call for the native engine.
- Added semantics-guarded dense exact-int routing, sparse exact-int open-addressing, CPython compact-int extraction, and safe exact-builtin typed partitions.
- Fixed live-gate discovery/binding when generated operands require `EXTENDED_ARG`, including >255 constant and >255 local indexes.
- Fixed native dispatcher clone-lifetime/auxiliary-table handling uncovered by the expanded full test suite.
- Prevented automatic native-extension import on free-threaded CPython 3.13 and rejected live mode there rather than silently changing interpreter-wide GIL behavior.
- Retained the historical ctypes engine as a self-tested fallback and diagnostic baseline.

### Cross-task performance qualification

- Added an identical-source real-backend live benchmark that validates portable/live plan selection before timing and measures repeated dispatch inside one outer function invocation.
- Added a 30-configuration cross-task matrix covering dense VMs, integer parsers, state machines, mixed event routing, sparse protocols, HTTP/RPC, heavy server handlers, direct/minimal controls, threaded safe modes, async isolation, and one-request-per-call server routing.
- The broad matrix records **202,798,080 timed dispatches** excluding warmups/correctness checks, plus separate 5–10 million-dispatch sustained-loop samples.
- On the certified CPython 3.13.5 host, 2,048-route random dense-VM routing measured roughly **393.3 ns portable vs 159.2 ns native live (2.47×)**; a 1,024-route 10-million-dispatch VM loop measured about **329.4 ns vs 169.0 ns (1.95×)**.
- The same evidence keeps negative controls visible: ordinary HTTP string routing is approximately tied, sparse template-friendly protocol routing can favor portable, heavy handler bodies dilute dispatch savings, and direct/minimal portable routes remain faster.
- Native live beat the historical ctypes live engine across the committed broad matrix, while workload-shape guidance now explicitly recommends portable for ordinary per-request HTTP/RPC routing.

### Packaging, documentation, and validation

- Added setuptools build integration for the optional `_livegate.c` extension and source-distribution inclusion of C/CSV benchmark evidence.
- Linux release wheels are built by GitHub Actions with cibuildwheel in a manylinux container; the release workflow rejects raw `linux_x86_64` wheels before GitHub Release or PyPI staging.
- Added dedicated live-switch and specialization architecture guides; updated README, architecture, compatibility, benchmark, release, repository metadata, and smoke-test guidance for 1.2.0.
- Qualification baseline records **450/450 tests** and **1,239,100 calls** through the full live-switch compatibility harness under CPython dev mode.
- Internal `v121`/`v122` benchmark filenames remain engineering evidence identifiers, not package versions.

## 1.1.0 — 2026-08-21

Performance-evidence, verification, and documentation milestone for the CPython 3.13 extension suite. The runtime transformation engine remains semantically compatible with 1.0.4; this release strengthens the evidence and structural guards around the optimized paths and promotes the project to the 1.1 release line.

### Switch scaling and structural guarantees

- Added a reproducible route-scaling benchmark for **2 through 1,024** integer and string cases against generated `if/elif`, `match`, and hand-written bound `dict.get` baselines.
- Recorded the portable direct-value backend at roughly **43–50 ns per integer dispatch from 8 through 1,024 cases** on the certified CPython 3.13.5 run, while linear native chains grow with route count.
- Recorded median integer speedups of about **10× at 64 routes**, **37.73× at 256**, **68.96× at 512**, and **138.49× at 1,024** versus `if/elif`; string routing reaches **83.84×** at 1,024 routes on the same run.
- Added structural regression tests proving that the specialized direct-value executable bytecode remains bounded as the route table grows, with equivalent bounded-shape checks for expression-template and statement-template specialization.
- Kept small-switch crossover results visible: two-route native branching remains faster, and four-route routing is near the crossover. The benchmark is evidence for scaling, not a claim that every switch is faster at every size.

### Inline and goto evidence

- Added an intended-workload benchmark for frozen helper inlining, recording a **1.34× median speedup** over the ordinary helper call on the certified run.
- Added an explicit three-state-machine benchmark for strict goto, recording a **2.47× median speedup** over the explicit state-dispatch formulation while remaining within roughly **2.3%** of the naturally structured reference loop.
- Retained semantic differential checks before timing so benchmark results cannot mask an incorrect transformation.

### Documentation and release engineering

- Reworked the README benchmark section around reproducible evidence, crossover points, code-size behavior, and interpretation guidance.
- Audited and refined the security policy, compatibility boundary, architecture, contributor guide, repository setup, release procedure, benchmark guide, release notes, citation metadata, and repository metadata for the 1.1.0 line.
- Strengthened repository hygiene so release-sensitive documentation and current benchmark evidence must agree with the package version.
- Preserved the hardened GitHub Release / PyPI Trusted Publishing flow, metadata preflight, and stable-vs-preview tag separation.
- Retains CPython `>=3.13,<3.14`, MPL-2.0, and the certified `bytecode>=0.17,<0.18` runtime dependency boundary.

## 1.0.4 — 2026-08-21

Benchmark and documentation release. Runtime transformation semantics are unchanged from 1.0.3.

### Benchmarking and documentation

- Added a reproducible plain-CPython-vs-extension benchmark covering switch dispatch, function inlining, and strict goto.
- Published the README benchmark table from the committed JSON evidence under `benchmarks/results/`.
- Added benchmark methodology and interpretation notes so speedups and slowdowns are presented rather than selectively reported.
- Added attribution to [Entian's `goto`](https://entrian.com/goto/) as an inspiration for the goto extension's source-level label/jump idea.
- Updated public release metadata and documentation to 1.0.4.

### Packaging

- Retains CPython `>=3.13,<3.14`, MPL-2.0, and the certified `bytecode>=0.17,<0.18` runtime dependency boundary.
- Retains the hardened GitHub Release and PyPI Trusted Publishing workflow.

## 1.0.3 — 2026-08-21

Initial public release of `cpython-extensions`.

### Switch

- CPython 3.13 multi-way dispatch with portable production lowering.
- Python-equality and exact-type case-key modes.
- Guarded cases, fallthrough, compact-route controls, and transformation reports.
- Optional low-level live backends remain explicit opt-ins; portable behavior is the production default.

### Inline

- Registered-function bytecode inlining with profitability analysis.
- `binding="frozen"` for stable private helpers and `binding="guarded"` for replaceable or reconfigurable targets.
- Guarded deoptimization for binding, `__code__`, defaults, descriptors, partials, and supported callable-state changes.
- Shared inline regions, constant/default specialization, CFG/data-flow optimization, expansion limits, and lifecycle-safe registration.

### Goto

- Local `goto .label` / `label .label` pseudo-statements for source-file functions.
- Strict exception-region and control-flow validation by default.
- Extended-jump handling, transformation telemetry, and fail-closed verification.

### Repository and packaging

- CPython `>=3.13,<3.14`; runtime dependency `bytecode>=0.17,<0.18`.
- Mozilla Public License 2.0 (`MPL-2.0`).
- Multi-platform CI for Linux, Windows, and macOS; dev-mode, allocator-debug, branch-coverage, artifact-smoke, CodeQL, dependency-review, and stress workflows.
- Reproducible wheel/sdist tooling and tag-driven GitHub Releases.
- PyPI Trusted Publishing support is present but disabled until explicitly configured.
- Benchmark drivers and recorded evidence are organized under `benchmarks/`.
- Comprehensive usage, architecture, compatibility, contribution, security, and release documentation.

### Validation

- 370/370 package tests on the certified CPython 3.13.5 baseline.
- 81% branch-aware package coverage against an 80% repository gate.
- 19,241,648 full-scale stress operations in the release qualification pass.
- 1,167 generated code objects independently verified by the deep control-flow harness.
