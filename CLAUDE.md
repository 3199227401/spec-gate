# CLAUDE.md

`spec-gate` is a SpecBench-grounded coding methodology, portable Agent Skills suite, and zero-dependency Python 3.10+ CLI (`specgate`) enforcing specification quality, clean-context black-box verification, and capability-level FCR gating.

## Progressive Disclosure

Load context strictly on demand instead of reading the whole repository up front:

1. Start here to route your task to the matching skill and directory.
2. Read only the relevant `skills/<name>/SKILL.md` for your current phase.
3. Open `skills/<name>/references/*.md` only when applying detailed rules, checklists, or taxonomy triage.
4. When implementing from a `spec.md`, read all 8 sections in small slices before editing code, and re-read State Model, Error Handling, and Cross-View Invariants at every hand-off.
5. When generating black-box tests (`spec-verify`), DO NOT read implementation source code before writing tests.

## Entrypoint Map

| Task | Read first | Reference |
| --- | --- | --- |
| Write or normalize a `spec.md` | `skills/spec-author/SKILL.md` | `spec/ears-spec-standard.md`, `template/spec.md` |
| Implement code from a `spec.md` | `skills/spec-implement/SKILL.md` | `skills/spec-implement/references/handoff-checklist.md` |
| Write independent black-box tests | `skills/spec-verify/SKILL.md` | `skills/spec-verify/references/oracle-decoupling.md` |
| Gate and diagnose failures with FCR | `skills/fcr-gate/SKILL.md` | `skills/fcr-gate/references/failure-taxonomy.md` |
| Understand SpecBench evidence | `docs/methodology.md` | `docs/roadmap.md` |
| Inspect end-to-end demo | `examples/kv-ledger/spec.md` | `examples/kv-ledger/tests/test_blackbox.py` |
| Create a new portable skill | `template/skill/SKILL.md` | `skills/*/` |

## Verification Commands

Use Python 3.10+ stdlib only (no `pip install`, no `pytest` required):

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

## Guardrails

- Keep `AGENTS.md` and `CLAUDE.md` synchronized when adding skills, directories, or CLI flags.
- Treat `specgate` exit codes strictly: `0` pass, `1` gate failure, `2` usage or missing-file error.
- Never leak internal design details into `spec.md`, and never read implementation code before writing black-box tests.
