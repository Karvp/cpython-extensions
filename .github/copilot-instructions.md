# Repository instructions

- Target CPython 3.13 unless a compatibility expansion is explicitly being qualified.
- Preserve observable Python semantics; never add test- or benchmark-specific shortcuts.
- Bytecode transformations must fail closed when structural assumptions cannot be proven.
- Keep conservative defaults: portable switch, strict goto, documented inline policies, and plan-aware `live_threshold` behavior.
- Treat exception tables, stack depth, source locations, evaluation order, descriptors, rebinding, suspension, instrumentation, and concurrency as observable where relevant.
- Add focused regression coverage for semantic fixes and generated/adversarial coverage for generalized bytecode changes.
- Keep runtime qualification bounded, deterministic, package-owned, thread-safe, and free of application-callable execution; defer mutation-sensitive probes to full diagnostics/first use.
- `src/python_extensions/_version.py` is the single version source.
- Current source licensing is GPL-3.0-only; historical release licenses remain historical facts.
- Before proposing changes, run `python -m pytest`, `python -m compileall -q src tests tools benchmarks/scripts`, and `python tools/check_repo.py`.
