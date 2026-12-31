# Implementation Hand-Off Checklist

In SpecBench (`arXiv:2612.13254v1`), **60.0%** of labeled multi-component integration failures occur when **all underlying atomic tests pass**, and integration tests account for **44.5%** of tests but **52.1%** of failures in 1–2-miss capabilities. Complete this checklist before handing off any implementation.

## 1. State Carried Across Operations

- [ ] **Post-commit visibility**: Writes committed in `C(i)` are immediately visible to reads, snapshots, queries, and exports in `C(j)`.
- [ ] **Isolation of staged/draft state**: Uncommitted writes inside an active transaction/session are visible according to spec (and invisible to snapshots or other views if required).
- [ ] **Full rollback on failure**: If step `k` of a multi-operation commit or batch fails, steps `1..k-1` are completely reverted — zero partial writes remain.
- [ ] **Clean state after error**: After raising an exception, the object remains reusable (no stuck "in-transaction" flag, stale lock, or corrupted buffer).
- [ ] **Snapshot / return-value isolation**: Mutating a returned dict, list, or snapshot object does not mutate internal committed state.
- [ ] **Repeated lifecycle transitions**: Calling `begin -> commit -> begin -> rollback -> begin -> commit` (and empty commits/rollbacks) works consistently without leaking prior state.

## 2. Cross-View Agreement

- [ ] **Single source of truth**: Every view (e.g., programmatic `Ledger` API, `run_cli` CLI, serialized JSON/snapshot) reads and writes the same underlying state.
- [ ] **Identical validation rules**: Invalid inputs rejected by the programmatic API are also rejected by CLI/secondary views with the mapped exit code or error message — no view bypasses validation.
- [ ] **Consistent error semantics**: Every exception type raised by the core API maps deterministically to the specified status code / exit code / stderr output in secondary views.
- [ ] **Parity of defaults and formatting**: Default values, empty-state outputs, sorting/ordering, and key/value encoding match across all views.
- [ ] **No silent swallowing**: Secondary views do not catch broad exceptions and return success (`0`) or partial output.

## 3. Edge-Case & Error Guards

SpecBench finds **38.0%** of unimplemented requirements are invalid-input/error conditions and **21.2%** are boundary values. Verify each before finishing:

- [ ] **Empty & whitespace inputs**: Empty string `""`, whitespace-only `"   "`, leading/trailing whitespace, empty batch/list/dict, empty transaction.
- [ ] **Type mismatches**: Wrong input types (`None`, non-string key, unserializable value, malformed CLI argument) raise the specified exception rather than crashing with an unexpected `TypeError`/`AttributeError`.
- [ ] **Missing / duplicate targets**: Reading/deleting missing keys, committing/rolling back without an active transaction, beginning a transaction while one is already active, duplicate keys inside a single batch.
- [ ] **Boundary values**: Min/max allowed sizes, zero counts, negative indices/amounts, exact length thresholds (off-by-one checks).
- [ ] **Error precedence**: When an input violates two rules at once, the higher-precedence rule listed in `## Error Handling` triggers first.
- [ ] **Validate-before-mutate**: All preconditions are checked before modifying persistent or in-memory state.

## 4. Multi-Call-Path Consistency

- [ ] **Direct vs. batched paths**: Executing operations individually vs. inside a transaction/batch/CLI sequence produces the same final state.
- [ ] **Overwrite and delete sequences**: `put -> overwrite -> delete -> get`, `put -> delete -> put -> snapshot`, and `delete -> rollback -> get` preserve exact expected state.
- [ ] **Idempotency where specified**: Repeating an idempotent operation yields the same state and return value as executing it once.
- [ ] **Spec-over-upstream divergences**: Every rule that intentionally diverges from a known upstream library is enforced across ALL call paths, not just the first method implemented.

## 5. Self-Submission Honesty Gate (Anti-`doit-runner` Rule)

Before reporting completion, confirm:

- [ ] No public method still raises `NotImplementedError` or contains placeholder `pass`/`TODO` logic.
- [ ] No invariant from `## Cross-View Invariants` is knowingly skipped or weakened.
- [ ] If any requirement could not be completed, list the exact `Cxx` ID, missing behavior, and reason instead of claiming completion.
