# Spec Writing Rules (SpecBench Table 6 Reference)

These normative authoring rules operationalize SpecBench (`arXiv:2612.13254v1`) Table 6 specification-quality guidelines for `spec-gate`. Follow every rule when writing or reviewing `## Capabilities`, `## State Model`, `## Error Handling`, and `## Cross-View Invariants`.

## 1. Verb Discipline

| Category | Allowed / Banned | Notes |
| --- | --- | --- |
| Required normative verbs | `must`, `shall`, `returns`, `raises` | Every capability section needs at least one. Use `must not` / `shall not` for prohibitions. |
| Banned vague modals | `can`, `may`, `should`, `typically`, `in most cases` | Flagged as errors by `specgate lint` (case-insensitive outside inline code spans and fenced code blocks). |
| Weak qualifiers to avoid | `usually`, `generally`, `etc.`, `and so on`, `appropriate`, `reasonable`, `gracefully` | Replace with exact conditions, bounds, or error types. |

### Before / After Rewrites

| Anti-Pattern (Ambiguous) | Corrected (EARS Normative) |
| --- | --- |
| "Keys can be strings and should typically be non-empty." | "Keys must be non-empty `str` values with no leading or trailing whitespace. Passing an empty or whitespace-only key raises `InvalidKeyError`." |
| "The CLI may return an error code if something goes wrong." | "When `run_cli` receives an invalid key, it returns exit code `2` and writes a non-empty error message to `stderr` without modifying ledger state." |
| "Rollback should generally undo recent writes." | "When a transaction aborts or raises during commit, `Ledger` shall discard all staged writes from that transaction and must leave committed entries unchanged." |
| "Use an internal hash map helper and store snapshots in `state.json`." | "`Ledger.snapshot()` returns a shallow mapping copy of all committed key-value pairs; mutating the returned mapping must not alter committed ledger state." |

## 2. Table 6 Core Rules

1. **State public, observable facts only.** Specify inputs, outputs, return types, exceptions, exit codes, and externally visible state transitions. Exclude internal algorithms, private helpers, file layout, data structure choices, and `repr` formatting unless they are part of the public contract.
2. **Use strict normative language.** Replace advisory wording (`should`, `may`, `can`) with mandatory statements (`must`, `shall`, `returns`, `raises`). Define default values and optional behaviors deterministically.
3. **Specify exact boundaries and edge cases.** State inclusive vs. exclusive bounds, empty-collection behavior, duplicate handling, case sensitivity, whitespace trimming, ordering guarantees, and numeric overflow/negative values. SpecBench reports **21.2%** of unimplemented requirements are boundary values.
4. **Make every failure path explicit.** For every invalid input, precondition violation, or conflicting state, name the exact exception class (or CLI exit code / error field), the trigger condition, precedence when multiple rules fail, and whether state is mutated. SpecBench reports **38.0%** of unimplemented requirements are invalid-input/error conditions.
5. **Define cross-view and cross-capability invariants.** State how state flows from one operation to the next and how parallel views (e.g., API vs. CLI, read vs. write, snapshot vs. live state) agree. Target **>= 5** explicit invariants (SpecBench median is 8.0).
6. **Lock exact public signatures and names.** Declare exact module names, import paths, function/class names, parameter names/order/defaults, return types, and exported exception types in `## Public API`. In SpecBench, **36/91** zero-score runs stemmed from public interface mismatches (concentrated in Rust/Java: 59/91).
7. **Keep terminology uniform.** Assign one canonical term per concept (e.g., "committed entry" vs. "staged write") and reuse it identically across all 8 sections. Do not mix synonyms like "row", "record", "item", and "entry" for the same entity.
8. **Write complete, self-contained sentences.** Avoid ambiguous pronouns ("it", "this", "that") when multiple entities exist in the sentence. State subject, trigger, action, and observable outcome.
9. **Separate requirements from rationale and examples.** Keep narrative context in `## Product Overview`, out-of-scope items in `## Non-Goals`, and multi-step illustrations in `## Example Workflows`. Examples must be consistent with normative rules and must not introduce undeclared requirements.
10. **Enforce spec-over-upstream mutations.** When replacing, subsetting, or re-implementing a well-known library or protocol, list every intentional difference explicitly in a dedicated table or subsection under `## Capabilities` or `## Non-Goals`. State both what the upstream library does and what this spec requires instead so implementers cannot rely on pre-training memorization.

## 3. Spec-Over-Upstream Mutation Template

When adapting a known library (e.g., SQLite, argparse, dict-like stores, HTTP routers), add explicit rules like:

| Behavior | Upstream Default | This Spec Requires |
| --- | --- | --- |
| Key lookup with whitespace | Preserves key verbatim | Raises `InvalidKeyError` on leading/trailing whitespace |
| Nested transaction call | Supports savepoints | Raises `TransactionError` when a transaction is already active |
| Unknown CLI flag | Prints usage and exits `2` | Returns exit code `2` with no unhandled `SystemExit` |

## 4. Pre-Lint Self-Check

- Every capability section starts with a stable ID (`C01`, `C02`, ...) matching downstream `@capability("C01", ...)` test tags.
- Zero occurrences of `can`, `may`, `should`, `typically`, or `in most cases` in normative prose (only allowed inside code spans/blocks when literally naming a symbol or string).
- Zero occurrences of leaked internal-design phrases: `internal algorithm`, `private helper`, `file layout`, `repr formatting`.
- Every error mentioned in `## Capabilities` appears in `## Error Handling`, and every symbol mentioned in `## Example Workflows` appears in `## Public API`.
