---
name: spec-verify
description: Generate independent, clean-context black-box test oracles from spec.md without reading implementation source code, tag every test with @capability, audit public-API isolation, and validate non-triviality/solvability with stub-check. Use when asked to write black-box tests, build an independent test oracle, audit test leakage, or run stub-check.
---

# Spec Verify

Build an independent black-box test oracle that breaks the SpecBench **same-reading blind spot** (`arXiv:2612.13254v1`): 79.2% of agent runs pass 100% of their own tests while mean FCR is 60% vs 59% overall, and in 200/299 failing-requirement cases self-tests assert the exact same wrong output as the implementation.

## Reference Routing

| Open when you need to... | Read |
| --- | --- |
| set up clean-context subagent delegation, prevent source leakage, and run mutation/stub-check validation | `references/oracle-decoupling.md` |

## Hard Rule: Never Read Implementation Code

- **STOP before opening any implementation source file.** Generate all black-box tests strictly from `spec.md` in a clean context (fresh subagent or separate session that has never viewed the target implementation).
- Import and call **ONLY** symbols declared in `## Public API` of `spec.md`. Never import private `_` symbols, undeclared internal submodules, or access `obj._attr` internals.

## Workflow

1. **Read `spec.md` completely.** Map every capability (`C01`, `C02`, ...), every boundary value, every error condition, and every invariant in `## Cross-View Invariants` to planned test cases.
2. **Tag every test method with `@capability`.**
   ```python
   from specgate import capability

   @capability("C02", kind="integration", depends_on=("test_begin_and_commit", "test_rollback_discards_writes"))
   def test_failed_commit_leaves_no_partial_writes(self):
       ...
   ```
   - `cap_id`: capability ID matching `spec.md` (e.g., `"C01"`, `"C02"`, `"C03"`).
   - `kind`: `"atomic"` (single-operation or isolated rule) or `"integration"` (multi-operation hand-off or cross-view invariant).
   - `depends_on`: tuple of bare test method names (e.g., `("test_put_and_get",)`) for prerequisite atomic tests so `fcr` can detect hand-off failures automatically.
3. **Target high-miss SpecBench slices:**
   - **Invalid inputs & error paths** (38.0% of unimplemented requirements in SpecBench)
   - **Boundary values** (21.2% of unimplemented requirements)
   - **Cross-capability & cross-view hand-offs** (60.0% of integration failures occur when all atomic tests pass; agents write only 18.3% cross-capability tests vs 36.1% in SpecBench)
   - **Spec-over-upstream mutations** to defeat pre-training memorization
4. **Run the AST public-API audit (`api_audit`):**
   ```bash
   python -m specgate audit <spec.md> <tests.py>
   ```
   Pass `--json` for structured output. Fix every private import, undeclared submodule import, non-`self`/`cls` `._attr` access, undeclared symbol import, or missing `@capability` tag.
5. **Run the 2-way `stub-check` gate (non-triviality + solvability):**
   ```bash
   python -m specgate stub-check --spec <spec.md> --tests <tests.py> --stub-path <dir> [--ref-path <dir>]
   ```
   - `--stub-path` must pass **0% of tests** (proves tests are non-trivial and assert real behavior).
   - `--ref-path` (when provided) must pass **100% of tests** (proves the oracle is solvable and consistent with the spec).
   Pass `--json` for CI parsing.
6. **Hand off to `fcr-gate`** to evaluate candidate implementations without modifying tests to match buggy output.

## Output Checklist

- [ ] Tests authored in clean context with zero reads of implementation source
- [ ] Every `def test_*` decorated with `@capability(..., kind="atomic"|"integration", depends_on=(...))`
- [ ] Strong coverage of invalid inputs, boundaries, and cross-capability/cross-view hand-offs
- [ ] `python -m specgate audit <spec.md> <tests.py>` exits `0`
- [ ] `python -m specgate stub-check --spec <spec.md> --tests <tests.py> --stub-path <dir> [--ref-path <dir>]` exits `0`
