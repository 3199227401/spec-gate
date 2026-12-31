"""Unit and integration tests for spec-gate."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from specgate import capability
from specgate.api_audit import audit_tests
from specgate.cli import main as cli_main
from specgate.fcr import run_fcr_junit, run_fcr_tests
from specgate.spec_lint import lint_spec_file, lint_spec_text
from specgate.stub_check import check_stub_and_reference

REPO_ROOT = Path(__file__).resolve().parent.parent
KV_DIR = REPO_ROOT / "examples" / "kv-ledger"
KV_SPEC = KV_DIR / "spec.md"
KV_TESTS = KV_DIR / "tests" / "test_blackbox.py"
KV_REF = KV_DIR / "reference"
KV_STUB = KV_DIR / "stub"
KV_BUGGY = KV_DIR / "buggy_submission"


_VALID_SPEC = """# Demo Spec

## Product Overview
Demo overview.

## Non-Goals
- Persistence.

## Example Workflows
### Workflow A
Step 1.
### Workflow B
Step 2.

## Capabilities
### C01: Alpha
The system must store keys and returns stored values.
### C02: Beta
The system shall validate inputs and raises ValueError on invalid input.

## State Model
Keys must be non-empty strings.
Inline code examples like `can` and `should` are allowed.

```python
# Fenced code with typically, may, can, should, internal algorithm must be ignored.
def helper():
    return "in most cases"
```

## Error Handling
Invalid input raises ValueError.

## Cross-View Invariants
1. API and CLI must agree on valid keys.
2. Snapshot must match state.
3. Errors must not mutate state.
4. Rollback must restore state.
5. Delete must be idempotent.

## Public API
```python
from demo_mod import Widget, run_cli
```
"""


class TestCapabilityDecorator(unittest.TestCase):
    def test_decorator_metadata_and_validation(self) -> None:
        @capability("C01", kind="integration", depends_on=("test_a", "test_b"))
        def fn() -> None:
            pass

        self.assertEqual(getattr(fn, "_specgate_capability"), "C01")
        self.assertEqual(getattr(fn, "_specgate_kind"), "integration")
        self.assertEqual(getattr(fn, "_specgate_depends_on"), ("test_a", "test_b"))

        with self.assertRaises(ValueError):
            capability("C01", kind="invalid")
        with self.assertRaises(ValueError):
            capability("")


class TestSpecLint(unittest.TestCase):
    def test_valid_spec_passes_and_ignores_code(self) -> None:
        res = lint_spec_text(_VALID_SPEC)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])
        self.assertEqual(res.stats["capability_count"], 2)
        self.assertEqual(res.stats["invariant_count"], 5)
        self.assertIn("ok", res.to_dict())

    def test_kv_ledger_spec_clean(self) -> None:
        res = lint_spec_file(KV_SPEC)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.warnings, [])
        self.assertEqual(res.stats["capability_count"], 3)

    def test_missing_section_detected(self) -> None:
        broken = _VALID_SPEC.replace("## Non-Goals\n- Persistence.\n", "")
        res = lint_spec_text(broken)
        self.assertFalse(res.ok)
        self.assertTrue(any("Non-Goals" in e for e in res.errors))

    def test_vague_modal_verb_error(self) -> None:
        vague = _VALID_SPEC.replace(
            "Invalid input raises ValueError.",
            "Invalid input should typically raise ValueError.",
        )
        res = lint_spec_text(vague)
        self.assertFalse(res.ok)
        self.assertTrue(any("should" in e.lower() for e in res.errors))
        self.assertTrue(any("typically" in e.lower() for e in res.errors))

    def test_internal_design_phrase_warning(self) -> None:
        leaky = _VALID_SPEC.replace(
            "Keys must be non-empty strings.",
            "Keys must be non-empty strings; see internal algorithm and file layout.",
        )
        res = lint_spec_text(leaky)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(len(res.warnings), 2)
        self.assertTrue(any("internal algorithm" in w.lower() for w in res.warnings))
        self.assertTrue(any("file layout" in w.lower() for w in res.warnings))

    def test_capability_missing_normative_verb(self) -> None:
        bad_cap = _VALID_SPEC.replace(
            "The system must store keys and returns stored values.",
            "The system stores keys cleanly.",
        )
        res = lint_spec_text(bad_cap)
        self.assertFalse(res.ok)
        self.assertTrue(any("normative verb" in e.lower() for e in res.errors))


class TestAPIAudit(unittest.TestCase):
    def test_kv_ledger_blackbox_passes(self) -> None:
        res = audit_tests(KV_SPEC, KV_TESTS)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(res.test_count, 12)
        self.assertEqual(len(res.capability_map), 12)
        self.assertIn("capability_map", res.to_dict())

    def test_private_import_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / "test_bad.py"
            test_file.write_text(
                "import unittest\n"
                "from specgate import capability\n"
                "from kv_ledger import _validate_key\n"
                "class T(unittest.TestCase):\n"
                "    @capability('C01')\n"
                "    def test_one(self): pass\n",
                encoding="utf-8",
            )
            res = audit_tests(KV_SPEC, test_file)
            self.assertFalse(res.ok)
            self.assertTrue(any("_validate_key" in e for e in res.errors))

    def test_undeclared_submodule_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / "test_bad.py"
            test_file.write_text(
                "import unittest\n"
                "from specgate import capability\n"
                "from kv_ledger.internal import helper\n"
                "class T(unittest.TestCase):\n"
                "    @capability('C01')\n"
                "    def test_one(self): pass\n",
                encoding="utf-8",
            )
            res = audit_tests(KV_SPEC, test_file)
            self.assertFalse(res.ok)
            self.assertTrue(any("kv_ledger.internal" in e for e in res.errors))

    def test_undeclared_public_symbol_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / "test_bad.py"
            test_file.write_text(
                "import unittest\n"
                "from specgate import capability\n"
                "from kv_ledger import secret_api\n"
                "class T(unittest.TestCase):\n"
                "    @capability('C01')\n"
                "    def test_one(self): pass\n",
                encoding="utf-8",
            )
            res = audit_tests(KV_SPEC, test_file)
            self.assertFalse(res.ok)
            self.assertTrue(any("secret_api" in e for e in res.errors))

    def test_non_self_private_attribute_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / "test_bad.py"
            test_file.write_text(
                "import unittest\n"
                "from specgate import capability\n"
                "from kv_ledger import Ledger\n"
                "class T(unittest.TestCase):\n"
                "    def setUp(self):\n"
                "        self._ok = True\n"
                "    @capability('C01')\n"
                "    def test_one(self):\n"
                "        obj = Ledger()\n"
                "        return obj._store\n",
                encoding="utf-8",
            )
            res = audit_tests(KV_SPEC, test_file)
            self.assertFalse(res.ok)
            self.assertEqual(len(res.errors), 1)
            self.assertIn("._store", res.errors[0])

    def test_missing_capability_tag_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / "test_bad.py"
            test_file.write_text(
                "import unittest\n"
                "from kv_ledger import Ledger\n"
                "class T(unittest.TestCase):\n"
                "    def test_untagged(self):\n"
                "        Ledger()\n",
                encoding="utf-8",
            )
            res = audit_tests(KV_SPEC, test_file)
            self.assertFalse(res.ok)
            self.assertTrue(any("missing @capability" in e for e in res.errors))


class TestFCR(unittest.TestCase):
    def test_reference_scores_100_percent(self) -> None:
        res = run_fcr_tests(KV_TESTS, KV_REF, min_fcr=1.0)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.pass_rate, 1.0)
        self.assertEqual(res.fcr, 1.0)
        self.assertEqual(res.resolved, 1)
        self.assertEqual(res.hand_off_failures, [])

    def test_buggy_submission_specbench_signature(self) -> None:
        res = run_fcr_tests(KV_TESTS, KV_BUGGY)
        self.assertTrue(res.ok)
        self.assertGreaterEqual(res.pass_rate, 0.80)
        self.assertLess(res.fcr, 0.40)
        self.assertEqual(res.resolved, 0)
        self.assertEqual(res.solved_capabilities, 1)
        self.assertEqual(res.total_capabilities, 3)
        self.assertGreaterEqual(len(res.hand_off_failures), 1)
        hf_names = {h["test"] for h in res.hand_off_failures}
        self.assertIn("test_apply_batch_atomicity_on_failure", hf_names)

    def test_min_fcr_gating_failure(self) -> None:
        res = run_fcr_tests(KV_TESTS, KV_BUGGY, min_fcr=0.5)
        self.assertFalse(res.ok)
        self.assertLess(res.fcr, 0.5)

    def test_junit_xml_and_manifest_mode(self) -> None:
        xml_content = """<?xml version="1.0" encoding="utf-8"?>
<testsuite name="suite" tests="3" failures="1" errors="0">
  <testcase classname="pkg.TestDemo" name="test_atom_a" />
  <testcase classname="pkg.TestDemo" name="test_atom_b" />
  <testcase classname="pkg.TestDemo" name="test_integ_ab">
    <failure message="assertion failed">details</failure>
  </testcase>
</testsuite>
"""
        manifest = {
            "pkg.TestDemo.test_atom_a": {"capability": "C01", "kind": "atomic", "depends_on": []},
            "test_atom_b": {"capability": "C02", "kind": "atomic", "depends_on": []},
            "pkg.TestDemo.test_integ_ab": {
                "capability": "C02",
                "kind": "integration",
                "depends_on": ["test_atom_a", "test_atom_b"],
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "results.xml"
            man_path = Path(tmp) / "manifest.json"
            xml_path.write_text(xml_content, encoding="utf-8")
            man_path.write_text(json.dumps(manifest), encoding="utf-8")

            res = run_fcr_junit(xml_path, man_path)
            self.assertTrue(res.ok)
            self.assertEqual(res.passed, 2)
            self.assertEqual(res.total, 3)
            self.assertAlmostEqual(res.fcr, 0.5)
            self.assertEqual(res.resolved, 0)
            self.assertEqual(len(res.hand_off_failures), 1)
            self.assertEqual(res.hand_off_failures[0]["test"], "test_integ_ab")


class TestStubCheck(unittest.TestCase):
    def test_stub_and_reference_pass(self) -> None:
        res = check_stub_and_reference(KV_TESTS, KV_STUB, ref_path=KV_REF, spec_path=KV_SPEC)
        self.assertTrue(res.ok, res.errors)
        assert res.stub_report is not None and res.ref_report is not None
        self.assertEqual(res.stub_report.passed, 0)
        self.assertEqual(res.stub_report.total, 12)
        self.assertEqual(res.ref_report.passed, 12)

    def test_stub_with_trivial_passing_test_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp) / "stub"
            stub_dir.mkdir()
            (stub_dir / "toy.py").write_text("def ok(): return True\n", encoding="utf-8")
            test_file = Path(tmp) / "test_toy.py"
            test_file.write_text(
                "import unittest\n"
                "from specgate import capability\n"
                "from toy import ok\n"
                "class T(unittest.TestCase):\n"
                "    @capability('C01')\n"
                "    def test_trivial_pass(self): self.assertTrue(ok())\n",
                encoding="utf-8",
            )
            res = check_stub_and_reference(test_file, stub_dir)
            self.assertFalse(res.ok)
            self.assertTrue(any("test_trivial_pass" in e for e in res.errors))

    def test_ref_with_failing_test_fails(self) -> None:
        res = check_stub_and_reference(KV_TESTS, KV_STUB, ref_path=KV_BUGGY, spec_path=KV_SPEC)
        self.assertFalse(res.ok)
        self.assertTrue(any("test_apply_batch_atomicity_on_failure" in e for e in res.errors))


class TestCLIExitCodes(unittest.TestCase):
    def test_all_subcommands_exit_codes(self) -> None:
        self.assertEqual(cli_main(["lint", str(KV_SPEC)]), 0)
        self.assertEqual(cli_main(["lint", str(KV_DIR / "missing.md")]), 2)

        self.assertEqual(cli_main(["audit", str(KV_SPEC), str(KV_TESTS)]), 0)
        self.assertEqual(cli_main(["audit", str(KV_SPEC), str(KV_DIR / "missing.py")]), 2)

        self.assertEqual(
            cli_main(
                [
                    "stub-check",
                    "--spec",
                    str(KV_SPEC),
                    "--tests",
                    str(KV_TESTS),
                    "--stub-path",
                    str(KV_STUB),
                    "--ref-path",
                    str(KV_REF),
                ]
            ),
            0,
        )
        self.assertEqual(
            cli_main(
                [
                    "stub-check",
                    "--spec",
                    str(KV_SPEC),
                    "--tests",
                    str(KV_TESTS),
                    "--stub-path",
                    str(KV_STUB),
                    "--ref-path",
                    str(KV_BUGGY),
                ]
            ),
            1,
        )

        self.assertEqual(
            cli_main(["fcr", "--tests", str(KV_TESTS), "--target-path", str(KV_REF), "--min-fcr", "1.0"]),
            0,
        )
        self.assertEqual(
            cli_main(["fcr", "--tests", str(KV_TESTS), "--target-path", str(KV_BUGGY), "--min-fcr", "0.8"]),
            1,
        )
        self.assertEqual(cli_main(["fcr", "--tests", str(KV_TESTS)]), 2)

        proc = subprocess.run(
            [sys.executable, "-m", "specgate", "lint", str(KV_SPEC), "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])


if __name__ == "__main__":
    unittest.main()
