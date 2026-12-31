# AGENTS.md

`spec-gate` provides a SpecBench-grounded coding methodology, portable Agent Skills, and a zero-dependency Python 3.10+ CLI (`specgate`) for 8-part EARS specs, AST black-box test auditing, stub/reference checks, and capability-level FCR gating.

## Repository Map

| Path | Role |
| --- | --- |
| `docs/methodology.md` | SpecBench (`arXiv:2612.13254v1`) distillation: root causes, laws, formulas, Table 6 rules. |
| `docs/roadmap.md` | Milestones M1-M4, acceptance criteria, and issue breakdown. |
| `spec/ears-spec-standard.md` | Normative English standard for the 8-part EARS `spec.md`. |
| `template/spec.md` | Lint-clean 8-part EARS specification starter template. |
| `template/skill/SKILL.md` | Open Agent Skills starter template (YAML frontmatter + body). |
| `skills/spec-author/` | Turn fuzzy requirements into a validated 8-part EARS `spec.md`. |
| `skills/spec-implement/` | Slice-read specs, lock public API first, implement across hand-offs. |
| `skills/spec-verify/` | Clean-context black-box oracle tests tagged with `@capability`. |
| `skills/fcr-gate/` | FCR gating, hand-off failure detection, and failure taxonomy triage. |
| `specgate/` | Stdlib-only CLI (`spec_lint`, `api_audit`, `stub_check`, `fcr`, `cli`). |
| `examples/kv-ledger/` | End-to-end demo (`spec.md`, `reference/`, `stub/`, `buggy_submission/`, `tests/`). |
| `tests/` | Unit tests (`python -m unittest discover -s tests -v`). |

## Core Workflow

1. Author or normalize requirements using `skills/spec-author/SKILL.md` and `spec/ears-spec-standard.md`.
2. Lint the specification before implementation or test authoring.
3. Generate black-box tests in a clean context using `skills/spec-verify/SKILL.md` without reading implementation source code.
4. Implement against the locked public API using `skills/spec-implement/SKILL.md`.
5. Run `audit`, `stub-check`, and `fcr` via `skills/fcr-gate/SKILL.md`.

## Verification Commands

Run from the repository root (Python 3.10+ stdlib only; no third-party installs):

```text
python -m unittest discover -s tests -v
python -m specgate lint examples/kv-ledger/spec.md
python -m specgate lint template/spec.md
python -m specgate audit examples/kv-ledger/spec.md examples/kv-ledger/tests/test_blackbox.py
python -m specgate stub-check --spec examples/kv-ledger/spec.md --tests examples/kv-ledger/tests/test_blackbox.py --stub-path examples/kv-ledger/stub --ref-path examples/kv-ledger/reference
python -m specgate fcr --tests examples/kv-ledger/tests/test_blackbox.py --target-path examples/kv-ledger/reference --min-fcr 1.0
python -m specgate fcr --tests examples/kv-ledger/tests/test_blackbox.py --target-path examples/kv-ledger/buggy_submission
```

## CLI Contract

- `python -m specgate lint <spec.md> [--json]`
- `python -m specgate audit <spec.md> <tests.py> [--json]`
- `python -m specgate stub-check --spec <spec.md> --tests <tests.py> --stub-path <dir> [--ref-path <dir>] [--json]`
- `python -m specgate fcr --tests <tests.py> --target-path <dir> [--min-fcr <float>] [--json]`
- `python -m specgate fcr --junit-xml <path> --manifest <json> [--min-fcr <float>] [--json]`

## Conventions

- Keep `specgate/` strictly zero-dependency Python stdlib.
- Never import private `_` symbols or undeclared submodules in black-box tests.
- Never modify `spec.md` merely to excuse a failing implementation.
- Preserve exact exit codes: `0` pass, `1` gate failure, `2` bad args or missing files.
