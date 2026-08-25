# Contributing

The current release is **1.3.3** and the supported interpreter line is CPython 3.13.x.

## Engineering principles

Changes should preserve these project rules:

- preserve observable Python semantics for the selected mode;
- fail closed when a transformation cannot prove its structural assumptions;
- prefer general-purpose parser/compiler/runtime improvements over fixture-specific shortcuts;
- keep portable switch and strict goto as conservative defaults;
- treat exception tables, stack depth, evaluation order, descriptors, rebinding, tracing-sensitive state, suspension, and concurrency as observable where relevant;
- keep adaptive state bounded;
- separate correctness gates from performance evidence.

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# POSIX:   source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

## Required local checks

Run at least:

```bash
python -m compileall -q src tests tools benchmarks/scripts
python -m pytest
python tools/check_repo.py
```

For bytecode/runtime-sensitive changes, also run the isolated development-mode suite:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -X dev -W error -m pytest
```

Windows PowerShell equivalent:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
python -X dev -W error -m pytest
Remove-Item Env:PYTEST_DISABLE_PLUGIN_AUTOLOAD
```

Run focused stress/differential harnesses for the subsystem you changed. Native `_livegate` changes require the native-enabled live-switch tests and runtime diagnostics.

## Testing expectations

Transformation changes should cover both successful and rejected shapes. In particular, consider:

- argument evaluation order and exceptions;
- generators, coroutines, and async generators;
- recursion and nested transformed functions;
- closures, descriptors, defaults, and rebinding;
- protected exception regions and stack depth;
- tracing/monitoring behavior where the chosen optimization makes observability relevant;
- concurrency/re-entry contracts for explicit live modes;
- generic fallback/deoptimization for specialization and guarded inline binding;
- code-size and construction-time effects for large generated functions.

A verifier rejection is not something to work around unless the verifier itself is proven wrong.

## Performance changes

Present performance evidence in this order:

1. **Normal Python vs extension support** for a representative workload;
2. **extension mode/backend selection** if the feature has multiple implementations;
3. **release-to-release implementation overhead** when the change targets construction, import, or profiling cost.

Validate outputs before timing, record the exact interpreter/platform, use repeatable traffic and multiple samples, and include controls where the optimization is expected to tie or lose. Do not keep a semantic shortcut solely because one microbenchmark improves.

Canonical drivers and retained evidence are documented in [benchmarks/README.md](benchmarks/README.md).

## Pull requests

A useful pull request includes:

- the problem and affected public contract;
- the implementation approach and why it is semantics-preserving;
- focused regression coverage;
- stress/differential coverage when bytecode structure changes;
- benchmark evidence for performance claims;
- documentation updates for user-visible behavior;
- release impact, if any.

Keep unrelated formatting/refactors out of semantic fixes when possible.

## Native extension changes

For `src/python_extensions/_livegate.c` or related build logic:

- preserve CPython 3.13 ABI/runtime checks;
- keep free-threaded behavior explicit and fail closed;
- validate native and ctypes paths against identical source/workloads;
- run `runtime_diagnostics(full=True)` on the target build;
- verify wheel tagging and installed-wheel behavior when packaging changes.

## Release-affecting changes

If a change requires a release, update the single version source, changelog/release notes, support metadata, and any evidence whose provenance actually changes. Do not rewrite historical benchmark/certification files to match a newer package version.

See [Releasing](docs/RELEASING.md).
