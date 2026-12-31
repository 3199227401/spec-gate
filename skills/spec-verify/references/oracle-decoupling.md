# Oracle Decoupling & Mutation Validation

In SpecBench (`arXiv:2612.13254v1`), **1,771/1,800** agent runs self-submitted, **79.2%** passed 100% of their own tests, yet mean FCR was **60%** vs **59%** overall. In **200/299** single-test failures where self-tests exercised the failing requirement, the self-tests asserted the **exact same wrong output** as the implementation because the same reading produced both.

## 1. Why Clean-Context Delegation Is Mandatory

When the same agent session reads `spec.md`, writes implementation code, and then writes tests, two failures happen:

1. **Shared misreading:** If the agent misread a boundary or error rule, both the code and the test encode the mistake.
2. **Implementation overfitting:** Tests import private helpers, skip invariants that the code omitted, or avoid triggering known brittle paths.

**Rule:** Always generate black-box tests in an isolated context whose inputs are **strictly**:
- `spec.md` (lint-clean)
- `skills/spec-verify/SKILL.md`
- Output test file path (e.g., `tests/test_blackbox.py`)

Explicitly **withhold**:
- Implementation source files (`src/`, `reference/`, `buggy_submission/`, etc.)
- Any implementation commit diff or author notes
- Author-written unit tests

## 2. Clean-Context Delegation Prompt Template

Use this exact contract when spawning a fresh subagent or separate CLI session:

```text
Role: Independent Black-Box Test Oracle Author
Allowed inputs: ONLY <path/to/spec.md>
Forbidden: Do NOT read, grep, or inspect any implementation source files.

Task:
1. Read <path/to/spec.md> completely.
2. Write <path/to/tests/test_blackbox.py> using Python unittest and ONLY symbols declared in ## Public API.
3. Decorate every `def test_*` with `@capability("<Cxx>", kind="atomic"|"integration", depends_on=(...))`.
4. Include:
   - Atomic tests for every capability, boundary value, and invalid input/error path.
   - Integration tests covering every item in ## Cross-View Invariants and multi-step state hand-offs (set `depends_on` to bare prerequisite atomic test names).
5. Run:
   - python -m specgate audit <spec.md> <tests.py>
   - python -m specgate stub-check --spec <spec.md> --tests <tests.py> --stub-path <stub_dir>
Do not weaken assertions to pass a failing candidate.
```

## 3. What `api_audit` Enforces

`python -m specgate audit <spec.md> <tests.py>` parses `spec.md`'s `## Public API` and AST-checks every test file:

- Rejects imports of private/underscore symbols (starting with `_`).
- Rejects imports from undeclared internal submodules of any declared public module (e.g., `kv_ledger._internal`, `kv_ledger.internal`).
- Rejects attribute accesses `x._foo` on any receiver other than `self` or `cls`.
- Rejects direct imports `from <declared_mod> import <sym>` for any `<sym>` missing from `## Public API`.
- Requires every `def test_*` function/method to carry `@capability(...)` with `kind` in `{"atomic", "integration"}`.
- Allows standard library, `unittest`, and `specgate` imports freely.

## 4. Three-Gate QC & Mutation Checks

SpecBench validates oracles with a 3-gate quality control pipeline:

| Gate | Command / Check | Pass Criterion | What It Catches |
| --- | --- | --- | --- |
| 1. Spec Alignment | `python -m specgate audit <spec.md> <tests.py>` + spec review | Exit `0`, zero undeclared/private refs | Implementation leakage, missing capability tags |
| 2. Non-Triviality | `python -m specgate stub-check --spec <spec.md> --tests <tests.py> --stub-path <stub_dir>` | **0% pass** on interface-only stub (`total_tests > 0`) | Tautological tests, missing assertions, import-only tests |
| 3. Solvability | Add `--ref-path <ref_dir>` to `stub-check` | **100% pass** on reference implementation | Ambiguous assertions, oracle bugs, mismatched signatures |

### Spec-Mutation Anti-Memorization Check

For modules resembling popular libraries, verify that at least one test asserts each deliberate **spec-over-upstream mutation**. If swapping in the upstream library still passes your suite, your oracle fails to catch memorization.

### Never Patch the Oracle to Match a Failing Submission

When a candidate fails an oracle test:
1. Re-read the exact sentence in `spec.md`.
2. If the test matches `spec.md`, the **implementation** is wrong — keep the test.
3. Only update a test when `spec.md` itself is ambiguous or the test contradicts `spec.md`. Then re-run `audit` and `stub-check`.
