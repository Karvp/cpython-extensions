## Summary

<!-- What problem does this solve? Keep the scope explicit. -->

## Semantics / compatibility

<!-- Which public contract is affected, and what observable behavior must remain unchanged? -->

## Validation

- [ ] Focused regression added or updated
- [ ] `python -m pytest`
- [ ] `python -m compileall -q src tests tools benchmarks/scripts`
- [ ] `python tools/check_repo.py`
- [ ] Relevant dev-mode / differential / stress harness run when needed
- [ ] Full runtime diagnostics checked when runtime/interpreter assumptions change
- [ ] Exact artifact checks run when packaging/release tooling changes
- [ ] User-facing documentation updated when behavior changes

## Performance

<!-- If performance changes: first compare normal Python vs extension support, then modes/backends, then version-to-version overhead when relevant. Include workload, Python/platform, correctness checks, raw evidence, and tradeoffs. -->

## Release impact

<!-- Note whether version, release notes, support metadata, evidence, or tag instructions must change. -->
