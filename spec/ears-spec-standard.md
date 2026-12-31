# 8-Part EARS Specification Standard

This document defines the normative structure, wording rules, and traceability tags required for every `spec.md` validated by `spec-gate`. It operationalizes the specification quality findings and Table 6 writing rules from SpecBench (`arXiv:2612.13254v1`).

## 1. Required 8-Part Structure

Every valid `spec.md` MUST contain these eight top-level `##` headings (matched case-insensitively):

| # | Heading | Minimum Content |
| --- | --- | --- |
| 1 | `## Product Overview` | Concise statement of what the system does, primary inputs/outputs, and externally observable views (for example, library API and CLI). |
| 2 | `## Non-Goals` | Explicit exclusions preventing scope creep and clarifying behaviors the system does not provide. |
| 3 | `## Example Workflows` | At least **2** concrete end-to-end workflows (`###` subsections or numbered/bulleted items) showing realistic inputs, state transitions, and observable outputs. |
| 4 | `## Capabilities` | At least **2** numbered capability subsections (`### C01: ...`, `### C02: ...`, ...). Each capability defines atomic rules, edge cases, and failure behavior. |
| 5 | `## State Model` | All externally observable entities, lifecycle states, persistence/isolation boundaries, and legal or illegal transitions. |
| 6 | `## Error Handling` | Explicit invalid-input conditions, boundary violations, conflict states, and exact exception types, error codes, or exit statuses. |
| 7 | `## Cross-View Invariants` | At least **5** numbered or bulleted invariants that hold across every operation, call path, and public view. |
| 8 | `## Public API` | A fenced code block or bulleted symbol declaration listing every public module, class, function, exception, and signature consumers are permitted to import. |

## 2. Normative Language Rules (EARS Style)

Requirement sections are: `## Capabilities`, `## State Model`, `## Error Handling`, and `## Cross-View Invariants`.

### 2.1 Banned Vague Modal Verbs

Outside inline code spans and fenced code blocks, requirement sections MUST NOT use vague modal verbs or hedging expressions:

- `can`
- `may`
- `should`
- `typically`
- `in most cases`

`python -m specgate lint` treats any whole-word match (case-insensitive) of these tokens in requirement sections as an **error**.

### 2.2 Required Normative Verbs

Every capability subsection under `## Capabilities` MUST contain at least one normative verb expressing deterministic obligation or observable outcome:

- `must`
- `shall`
- `returns`
- `raises`

Prefer EARS sentence patterns so each requirement is testable in isolation:

- **Ubiquitous:** The `<system>` must `<observable behavior>`.
- **Event-driven:** When `<trigger>`, the `<system>` shall `<observable behavior>` and returns `<value>`.
- **State-driven:** While `<state>`, the `<system>` must `<observable behavior>`.
- **Unwanted behavior:** If `<invalid condition>`, the `<system>` raises `<ErrorType>` and must leave `<state>` unchanged.

## 3. Explicit Failure Paths and Boundary Conditions

SpecBench found that **22.7%** of attributable failures are unimplemented requirements—led by invalid input/error conditions (**38.0%**) and boundary values (**21.2%**)—while **12.1%** of wrong-behavior failures are wrong error semantics. Therefore:

- State the exact exception class, error message contract (if any), or CLI exit code for every invalid input and illegal transition.
- Specify inclusive vs. exclusive bounds (`>= 0`, `> 0`, empty string, maximum length, duplicate keys, missing records).
- Specify atomicity and rollback guarantees: when an operation raises, state explicitly whether prior state remains unchanged.

## 4. Public Facts Only vs. Excluded Internal Design

A specification MUST describe only externally observable behavior. Exclude implementation-specific prescriptions that bias design or create brittle tests.

Avoid internal-design leakage phrases in requirement sections (`specgate lint` emits warnings for):

- `internal algorithm`
- `private helper`
- `file layout`
- `repr formatting`

Include: public signatures, input/output types, mutation effects, ordering guarantees, concurrency/isolation guarantees, error types, and cross-view agreement.

Exclude: private variable/function names, internal data structures (unless part of the public contract), unobservable helper decomposition, or incidental formatting.

## 5. Spec-Over-Upstream Mutation Rule

When a specification intentionally deviates from a well-known library, protocol, or upstream default (a spec mutation):

- State the deviation explicitly inside the affected capability and invariant.
- Declare in `## Product Overview` or `## Non-Goals` that this specification overrides any upstream convention on conflict.
- Test authors and implementers MUST treat `spec.md` as the single source of truth over pre-training defaults.

## 6. Public API Declaration Rules

The `## Public API` section acts as the contract boundary for `python -m specgate audit`.

- Declare public modules and symbols using standard Python imports inside a fenced code block (for example, `from my_pkg import Client, ClientError, run_cli`) or explicit bulleted symbol declarations.
- Never list underscore-prefixed (`_private`) symbols or undeclared internal submodules.
- Black-box tests audited by `specgate audit` are permitted to import only declared public symbols (plus stdlib, `unittest`, and `specgate`).

## 7. Capability & Test Traceability Tagging

Every requirement and test maps to a stable capability ID (`C01`, `C02`, ...):

- Use `@capability("C01", kind="atomic")` for single-operation, single-boundary, or single-error checks.
- Use `@capability("C02", kind="integration", depends_on=("test_a", "test_b"))` for multi-operation hand-offs, rollback across operations, or cross-view agreement checks.
- `depends_on` entries use bare test method names so `specgate fcr` can flag a **Hand-Off Failure** whenever an `integration` test fails while every atomic test it depends on passed.
- Aim for balanced integration coverage (SpecBench tasks average **44%** integration tests and **36.1%** cross-capability coverage).

## 8. Lint Verification

Before handing a `spec.md` to implementation or black-box test generation, run:

```text
python -m specgate lint <path/to/spec.md>
```

A specification is ready only when `lint` exits with code `0` and zero errors. Address all warnings before freezing the contract.
