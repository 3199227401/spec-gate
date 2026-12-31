---
name: fcr-gate
description: Run capability-level Full Capability Resolution (FCR) gating against black-box tests or JUnit XML manifests, detect cross-capability hand-off failures, and diagnose misses using the SpecBench failure taxonomy. Use when evaluating an implementation, gating CI/PRs on FCR, or triaging test failures.
---

# FCR Gate

Evaluate implementations by **Full Capability Resolution (FCR)** instead of raw Pass Rate. In SpecBench (`arXiv:2612.13254v1`), **84.9%** (519/611) of runs passing `>= 95%` of tests still fail `>= 1` capability, and FCR trails Pass Rate by **19–32 pp**.

```text
FCR(P)  = (1 / |C|) * sum_{c in C} prod_{t in T_c} r(t, P)
Pass(P) = (1 / |T|) * sum_{t in T} r(t, P)
Res(P)  = prod_{t in T} r(t, P)
```

A capability counts as **solved** if and only if **ALL** tests tagged with that capability pass.

## Reference Routing

| Open when you need to... | Read |
| --- | --- |
| classify failures across the 6 SpecBench classes and follow concrete remediation playbooks | `references/failure-taxonomy.md` |

## Commands

### 1. Run a Python `unittest` Suite Against a Target Implementation

Runs in an isolated subprocess (no module bleed across runs) and optionally enforces a minimum FCR threshold:

```bash
python -m specgate fcr --tests <tests.py> --target-path <dir> [--min-fcr <float>] [--json]
```

Exit codes: `0` if `fcr >= min_fcr` (or no threshold set), `1` on gate failure, `2` on bad args or missing files.

### 2. Score External / Multi-Language JUnit XML Results

Use a JSON manifest mapping each test name (or `classname.name`) to `{"capability": "C01", "kind": "atomic"|"integration", "depends_on": [...]}`:

```bash
python -m specgate fcr --junit-xml <path> --manifest <json> [--min-fcr <float>] [--json]
```

## Reading the Report

1. **Summary metrics:** Compare `Pass Rate`, `FCR`, and `Resolved`. A high Pass Rate paired with low FCR means localized bugs or missing edge cases are breaking whole capabilities (e.g., 10/12 passing = `83.3%` Pass Rate, yet `1/3` solved = `33.3%` FCR, `Resolved = 0`).
2. **Per-capability table:** Identify the exact capability IDs (`C01`, `C02`, ...) with `0` resolution. A single failing test flips that entire capability from solved to failed.
3. **Hand-Off Failures section:** Flags every failing `integration` test whose `depends_on` atomic tests **all passed**. Treat these as top priority — in SpecBench, **60.0%** of labeled multi-component integration failures occur when all underlying atomic tests pass.

## Triage Workflow

1. Run `python -m specgate fcr ... --min-fcr 1.0` (or the agreed gate threshold).
2. Group failing tests by capability and check `Hand-Off Failures` first.
3. Classify each failing test using the 6 SpecBench failure classes in `references/failure-taxonomy.md` (wrong value `41.4%`, wrong state `14.0%`, wrong error `12.1%`, crash `4.0%`, not implemented `22.7%`, missing interface `5.8%`).
4. Apply the targeted remediation in the implementation — **never** weaken black-box tests to pass a failing gate.
5. Re-run `specgate fcr` and confirm FCR, Pass Rate, and Hand-Off Failures all improve (do not rely on blind step/retry inflation: in SpecBench, extra steps beat median FCR in only `2/12` configs and extra test runs in only `3/12`).

## Output Checklist

- [ ] Exact `Pass Rate`, `FCR`, and `Resolved` reported (never Pass Rate alone)
- [ ] Every failing capability ID listed with its failure class from `references/failure-taxonomy.md`
- [ ] All `Hand-Off Failures` explicitly called out with their passing `depends_on` tests
- [ ] Remediation verified by re-running `python -m specgate fcr`
