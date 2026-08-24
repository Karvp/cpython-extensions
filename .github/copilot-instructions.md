# Repository instructions

- Target CPython 3.13 only unless a compatibility expansion is explicitly being certified.
- Preserve Python observable semantics for the selected mode; do not add test-specific or benchmark-specific shortcuts.
- Bytecode transformations must fail closed when structural assumptions cannot be proven.
- Keep production defaults conservative: portable switch, strict goto, and the documented inline binding/policy defaults. `live_threshold` auto opt-in must remain plan-aware.
- Add focused regression coverage for every semantic fix and generated/adversarial coverage for generalized bytecode changes.
- Run `python -m pytest`, `python -m compileall -q src tests`, and `python tools/check_repo.py` before proposing a change.
- Treat exception tables, stack depth, source locations, argument evaluation order, descriptors, rebinding, generators/async suspension, and concurrency as observable behavior where relevant.
- `src/python_extensions/_version.py` is the single version source.

- Import-time runtime qualification must be bounded, deterministic, package-owned, thread-safe, and must never execute application callables; expensive/mutation-sensitive probes belong in `runtime_diagnostics(full=True)` or first-use qualification.
- Current source/release licensing is GPL-3.0-only; preserve historical MPL-2.0 release records as historical facts.
