# SpecBench Failure Taxonomy & Remediation Playbooks

Grounded in SpecBench (`arXiv:2612.13254v1`) anatomy of **948 attributable failures** (of 1,000 sampled). Use this guide to classify every test failure reported by `python -m specgate fcr` and fix root causes systematically.

## Summary Breakdown

| Top-Level Bucket | Share | Failure Class | Share | Primary Symptom |
| --- | --- | --- | --- | --- |
| Code exists, wrong behavior | **71.5%** | Wrong value | **41.4%** | Returns incorrect output, ordering, type, or rounding |
| Code exists, wrong behavior | | Wrong state | **14.0%** | Partial write, stale cache, leaked transaction, mutated snapshot |
| Code exists, wrong behavior | | Wrong error | **12.1%** | Wrong exception type, wrong CLI exit code, missing error on bad input |
| Code exists, wrong behavior | | Crash | **4.0%** | Unhandled runtime exception (`AttributeError`, `KeyError`, `IndexError`, `TypeError`) |
| Not implemented | **22.7%** | Not implemented | **22.7%** | Branch omitted entirely (invalid input/error condition: **38.0%**; boundary value: **21.2%**) |
| Interface defect | **5.8%** | Missing interface | **5.8%** | Missing/renamed symbol, mismatched signature, wrong import path (`36/91` zero-score runs) |

## Remediation Playbooks

### 1. Wrong Value (`41.4%`)
- **Signal:** Assertion error comparing actual vs. expected return value, serialized output, or formatted string.
- **Root causes:** Misread boundary (off-by-one, inclusive vs. exclusive), wrong precedence, default mismatch, or coding from upstream library memory instead of a spec mutation.
- **Fix:** Re-read the exact sentence in `## Capabilities` (plus any spec-over-upstream table). Trace the failing input step by step and check boundary cases around it. Check whether sibling views (CLI vs. API) share the same logic.

### 2. Wrong State (`14.0%`)
- **Signal:** Often appears as a **Hand-Off Failure** — atomic tests pass, yet a multi-step `integration` test reads stale, corrupted, or partially committed state.
- **Root causes:** Mutating live state before validation succeeds, failing to roll back earlier ops when op `k` fails, returning a live internal reference instead of a copy, or leaving stale flags after an exception.
- **Fix:** Enforce validate-before-mutate, stage writes atomically (commit all or discard all), return defensive copies from snapshots/queries, and reset lifecycle flags in `try/except/finally`. Add or re-verify `references/handoff-checklist.md` in `spec-implement`.

### 3. Wrong Error (`12.1%`)
- **Signal:** Test expects `InvalidKeyError` or exit code `2`, but code raises `ValueError`/`KeyError`, returns `0`, or emits an unexpected error code.
- **Root causes:** Catch-all `except Exception` hiding specific types, missing mapping between core exceptions and CLI exit codes, or wrong validation precedence when two rules fail simultaneously.
- **Fix:** Re-read `## Error Handling`. Map every trigger condition to its exact exception class/exit code, preserve precedence order, and ensure secondary views translate exceptions deterministically rather than swallowing them.

### 4. Crash (`4.0%`)
- **Signal:** Unexpected unhandled exception on valid or boundary/invalid input (e.g., `None`, empty container, missing dict key, wrong type).
- **Root causes:** Missing guard clauses before indexing/attribute access or assuming preconditions guaranteed only on the happy path.
- **Fix:** Add explicit input-type and emptiness guards at the public API boundary so invalid inputs route cleanly to `## Error Handling`.

### 5. Not Implemented (`22.7%`)
- **Signal:** Feature branch, `NotImplementedError`, invalid-input check (**38.0%**), or boundary condition (**21.2%**) is simply absent.
- **Root causes:** Premature editing after reading only **7–19%** of tool calls, skipping tail sections of `spec.md`, or silent partial submission (`doit-runner` pattern).
- **Fix:** Re-read the full capability section plus `## State Model` and `## Error Handling`. Implement the omitted branch completely, verify sibling capabilities did not share the same omission, and confirm zero `NotImplementedError` stubs remain.

### 6. Missing Interface (`5.8%`)
- **Signal:** `ImportError`, `AttributeError`, or `TypeError` for unexpected/missing keyword argument — the #1 cause of zero-score runs (**36/91**; **59/91** in Rust/Java).
- **Root causes:** Renaming symbols, moving modules, altering parameter order/defaults, or omitting exported exceptions from `## Public API`.
- **Fix:** Diff your exported symbols and signatures verbatim against `## Public API` in `spec.md`. Re-export required symbols at the declared module path and never change the contract to match the implementation.

## Interpreting Hand-Off Failures

When `specgate fcr` prints a `Hand-Off Failure`, it means:
- `kind == "integration"`
- The integration test **failed**
- Every test listed in its `depends_on` tuple **passed**

Do **not** debug the individual atomic operations in isolation — they already pass. Inspect the **seam** between them:
1. State passed from prerequisite A to step B (mutated reference? missing commit? leaked draft?).
2. Error/rollback boundary when step B fails after step A succeeded.
3. View translation between programmatic API and CLI/serialization view.

## Anti-Pattern: Blind Retry Loops

SpecBench shows spending more compute rarely recovers missed capabilities: extra agent steps beat median FCR in only **2/12** configs, and extra test runs in only **3/12**. Always diagnose the failure class above and re-read the exact spec section before editing.
