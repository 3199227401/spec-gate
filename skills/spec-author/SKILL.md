---
name: spec-author
description: Turn fuzzy product ideas, tickets, or existing code contracts into a lint-clean 8-part EARS spec.md with strict normative verbs, explicit failure paths, cross-view invariants, and a locked Public API. Use when asked to write a spec, draft requirements, formalize a feature contract, or replace/mutate an existing library specification.
---

# Spec Author

Author self-contained, testable 8-part EARS specifications (`spec.md`) grounded in SpecBench (`arXiv:2612.13254v1`). Every requirement must be verifiable strictly through the declared public API with zero ambiguity and zero reliance on pre-trained assumptions.

## Reference Routing

| Open when you need to... | Read |
| --- | --- |
| apply the full Table 6 writing rules, modal-verb bans, anti-patterns, and spec-over-upstream mutation rules | `references/writing-rules.md` |

## Required 8-Part Structure

Every `spec.md` must contain these exact 8 `##` headings (matched case-insensitively by `specgate lint`):

1. `## Product Overview` — Problem, scope, core abstractions, and public views (e.g., library API, CLI, HTTP).
2. `## Non-Goals` — Explicit exclusions so implementers do not guess or over-build.
3. `## Example Workflows` — At least 2 end-to-end workflows (`###` subsections or numbered/bulleted items) chaining multiple capabilities.
4. `## Capabilities` — At least 2 capability subsections labeled `C01`, `C02`, ... (e.g., `### C01: Basic KV & Snapshot`). Each capability must contain at least one normative verb (`must`, `shall`, `returns`, `raises`).
5. `## State Model` — Persistent/in-memory entities, lifecycle transitions, ownership, isolation, and post-failure state guarantees.
6. `## Error Handling` — Complete error taxonomy, trigger conditions, precedence order, and exact exception types or exit codes.
7. `## Cross-View Invariants` — At least 5 numbered or bulleted invariants linking operations, views, or state transitions that must always hold.
8. `## Public API` — Fenced code block or bulleted symbol declarations locking exact import paths, class/function names, signatures, parameter types, return types, and exceptions.

## Workflow

1. **Extract scope and views.** Identify every user-facing entry point (API, CLI, config, serialized format) and every explicit non-goal.
2. **Draft capabilities and hand-offs.** Group requirements into cohesive `C01`/`C02`... capabilities. For each capability, write normal behavior, boundary values, invalid inputs, and interaction with prior/subsequent operations.
3. **Lock state and error contracts.** Document every state mutation and verify that every invalid input or failure condition specifies an exact error type/code and whether state remains unchanged.
4. **Declare cross-view invariants.** Write at least 5 testable invariants covering cross-capability hand-offs, cross-view agreement (e.g., CLI vs programmatic API), idempotency, and atomicity.
5. **Apply spec-over-upstream mutations.** When replacing or adapting a known library, explicitly state every deliberate divergence from upstream behavior so implementers cannot rely on pre-training memorization.
6. **Lock the Public API.** List exact imports and signatures in a fenced code block inside `## Public API`. Exclude internal modules, private helpers, file layout, and internal algorithms.
7. **Lint and fix until clean.** Run:
   ```bash
   python -m specgate lint <spec.md>
   ```
   Use `--json` for machine-readable CI/agent parsing:
   ```bash
   python -m specgate lint <spec.md> --json
   ```
   Resolve every error (missing section, vague modal verb, missing normative verb, insufficient workflows/capabilities/invariants) and every internal-design leakage warning before handing the spec to `spec-implement` or `spec-verify`.

## Hard Rules

- **Normative verbs only** in `Capabilities`, `State Model`, `Error Handling`, and `Cross-View Invariants`: use `must`, `shall`, `returns`, or `raises`.
- **Ban vague modals** outside inline code spans and fenced code blocks: never use `can`, `may`, `should`, `typically`, or `in most cases`.
- **Public facts only**: never specify `internal algorithm`, `private helper`, `file layout`, or `repr formatting` as requirements.
- **Explicit failure paths**: never leave invalid inputs, missing keys, empty inputs, or duplicate operations unspecified. In SpecBench, 38.0% of unimplemented requirements are invalid-input/error conditions and 21.2% are boundary values.

## Output Checklist

- [ ] All 8 required `##` headings present
- [ ] `>= 2` example workflows, `>= 2` capabilities (`C01`/`C02`...), `>= 5` cross-view invariants
- [ ] `## Public API` locks exact importable symbols and signatures
- [ ] `python -m specgate lint <spec.md>` exits `0` with 0 errors and 0 warnings
