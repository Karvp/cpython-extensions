## Summary

<!-- What problem does this solve? Keep the scope explicit. -->

## Semantics / compatibility

<!-- Which switch/specialization/inline/goto/runtime-qualification modes are affected? What observable behavior and compatibility boundary must remain unchanged? -->

## Validation

- [ ] Focused regression added or updated
- [ ] `python -m pytest`
- [ ] `python -m compileall -q src tests tools benchmarks/scripts`
- [ ] `python tools/check_repo.py`
- [ ] Relevant dev-mode / differential / stress harness run for transformation changes
- [ ] Import/full runtime-diagnostic behavior checked when interpreter/runtime assumptions change
- [ ] Exact artifact or packaging checks run when release tooling changes
- [ ] Documentation and changelog updated for user-visible behavior

## Performance

<!-- If performance changes, present evidence in this order when applicable: (1) normal Python vs extension support, (2) extension mode/backend comparison, (3) old-vs-new implementation overhead. Include the driver/arguments, Python/platform details, raw or committed evidence, and code-size/memory tradeoffs. Do not present a mode-vs-mode speedup as the adoption benefit. Explain why the optimization is general-purpose rather than fixture-specific. Do not use a machine-specific timing threshold as a correctness gate. -->

## Release impact

<!-- If this changes the public release state, confirm version, release notes, security/compatibility docs, benchmark evidence, certification/audit records, and tag instructions are synchronized. -->
