"""Capability-level FCR runner and JUnit XML evaluator."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import subprocess
import sys
from typing import Any
import xml.etree.ElementTree as ET

_RESULT_MARKER = "__SPECGATE_FCR_JSON__:"

_SUBPROCESS_RUNNER = r"""
import contextlib
import importlib.util
import io
import json
import sys
import traceback
import unittest
from pathlib import Path

MARKER = "__SPECGATE_FCR_JSON__:"

def _short_err(err_tuple):
    exc_type, exc_val, _ = err_tuple
    if exc_type is None:
        return ""
    msg = str(exc_val).strip().splitlines()
    first = msg[0] if msg else ""
    return f"{exc_type.__name__}: {first}" if first else exc_type.__name__

def _load_suite(tests_path: Path):
    loader = unittest.TestLoader()
    if tests_path.is_file():
        module_name = f"_specgate_target_tests_{tests_path.stem}"
        spec = importlib.util.spec_from_file_location(module_name, str(tests_path))
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load test module: {tests_path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = mod
        spec.loader.exec_module(mod)
        return loader.loadTestsFromModule(mod)
    return loader.discover(start_dir=str(tests_path), pattern="test*.py")

class _CollectingResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.records = []
        self._current = {}

    def _meta(self, test):
        method_name = getattr(test, "_testMethodName", test.id().split(".")[-1])
        method = getattr(test, method_name, None)
        cap = getattr(method, "_specgate_capability", None)
        kind = getattr(method, "_specgate_kind", "atomic")
        deps = list(getattr(method, "_specgate_depends_on", ()))
        cls = test.__class__
        classname = f"{cls.__module__}.{cls.__qualname__}"
        return {
            "id": test.id(),
            "name": method_name,
            "classname": classname,
            "capability": cap,
            "kind": kind,
            "depends_on": deps,
        }

    def startTest(self, test):
        super().startTest(test)
        rec = self._meta(test)
        rec["status"] = "passed"
        rec["message"] = ""
        self._current[test.id()] = rec

    def addFailure(self, test, err):
        super().addFailure(test, err)
        rec = self._current.get(test.id())
        if rec is not None and rec["status"] == "passed":
            rec["status"] = "failed"
            rec["message"] = _short_err(err)

    def addError(self, test, err):
        super().addError(test, err)
        rec = self._current.get(test.id())
        if rec is not None:
            rec["status"] = "error"
            rec["message"] = _short_err(err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        rec = self._current.get(test.id())
        if rec is not None:
            rec["status"] = "skipped"
            rec["message"] = str(reason)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            rec = self._current.get(test.id())
            if rec is not None:
                if issubclass(err[0], test.failureException):
                    if rec["status"] == "passed":
                        rec["status"] = "failed"
                        rec["message"] = _short_err(err)
                else:
                    rec["status"] = "error"
                    rec["message"] = _short_err(err)

    def stopTest(self, test):
        super().stopTest(test)
        rec = self._current.pop(test.id(), None)
        if rec is not None:
            self.records.append(rec)

def main():
    tests_path = Path(sys.argv[1]).resolve()
    target_path = Path(sys.argv[2]).resolve()
    repo_root = Path(sys.argv[3]).resolve()

    # Prepend repo_root and target_path (target_path takes highest precedence).
    sys.path.insert(0, str(repo_root))
    sys.path.insert(0, str(target_path))

    buf_out = io.StringIO()
    buf_err = io.StringIO()
    payload = {"ok": True, "records": [], "error": None}
    try:
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            suite = _load_suite(tests_path)
            result = _CollectingResult()
            suite.run(result)
            payload["records"] = result.records
    except BaseException as exc:
        payload["ok"] = False
        payload["error"] = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"

    sys.stdout.write(MARKER + json.dumps(payload) + "\n")

if __name__ == "__main__":
    main()
"""


@dataclass
class TestRecord:
    """Outcome and capability metadata for a single test."""

    id: str
    name: str
    classname: str
    status: str  # "passed" | "failed" | "error" | "skipped"
    capability: str | None = None
    kind: str = "atomic"
    depends_on: list[str] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "classname": self.classname,
            "status": self.status,
            "capability": self.capability,
            "kind": self.kind,
            "depends_on": list(self.depends_on),
            "message": self.message,
        }


@dataclass
class FCRResult:
    """Structured SpecBench capability-level FCR evaluation report."""

    ok: bool
    total: int
    passed: int
    failed: int
    skipped: int
    pass_rate: float
    fcr: float
    resolved: int
    solved_capabilities: int
    total_capabilities: int
    capabilities: dict[str, dict[str, Any]]
    hand_off_failures: list[dict[str, Any]]
    tests: list[TestRecord]
    error: str | None = None
    min_fcr: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "pass_rate": self.pass_rate,
            "fcr": self.fcr,
            "resolved": self.resolved,
            "solved_capabilities": self.solved_capabilities,
            "total_capabilities": self.total_capabilities,
            "capabilities": {k: dict(v) for k, v in self.capabilities.items()},
            "hand_off_failures": [dict(h) for h in self.hand_off_failures],
            "tests": [t.to_dict() for t in self.tests],
            "error": self.error,
            "min_fcr": self.min_fcr,
        }


def compute_fcr_report(
    records: list[TestRecord],
    *,
    min_fcr: float | None = None,
    error: str | None = None,
) -> FCRResult:
    """Compute Pass Rate, FCR, Resolved, per-capability stats, and hand-off failures."""
    total = len(records)
    passed = sum(1 for r in records if r.status == "passed")
    failed = sum(1 for r in records if r.status in ("failed", "error"))
    skipped = sum(1 for r in records if r.status == "skipped")
    pass_rate = (passed / total) if total > 0 else 0.0

    # Group per capability.
    cap_buckets: dict[str, list[TestRecord]] = {}
    for rec in records:
        if rec.capability:
            cap_buckets.setdefault(rec.capability, []).append(rec)

    capabilities: dict[str, dict[str, Any]] = {}
    for cap_id in sorted(cap_buckets):
        items = cap_buckets[cap_id]
        cap_total = len(items)
        cap_passed = sum(1 for r in items if r.status == "passed")
        cap_failed = sum(1 for r in items if r.status in ("failed", "error"))
        cap_skipped = sum(1 for r in items if r.status == "skipped")
        solved = cap_total > 0 and cap_passed == cap_total
        capabilities[cap_id] = {
            "total": cap_total,
            "passed": cap_passed,
            "failed": cap_failed,
            "skipped": cap_skipped,
            "solved": solved,
            "pass_rate": (cap_passed / cap_total) if cap_total > 0 else 0.0,
            "failing_tests": [r.name for r in items if r.status != "passed"],
        }

    total_capabilities = len(capabilities)
    solved_capabilities = sum(1 for c in capabilities.values() if c["solved"])
    fcr = (solved_capabilities / total_capabilities) if total_capabilities > 0 else 0.0
    resolved = 1 if (total > 0 and passed == total) else 0

    # Build lookup by bare test method name for depends_on matching.
    by_bare_name: dict[str, list[TestRecord]] = {}
    for rec in records:
        by_bare_name.setdefault(rec.name, []).append(rec)

    hand_off_failures: list[dict[str, Any]] = []
    for rec in records:
        if rec.kind != "integration" or rec.status not in ("failed", "error"):
            continue
        if not rec.depends_on:
            continue
        all_deps_passed = True
        for dep_name in rec.depends_on:
            matches = by_bare_name.get(dep_name)
            if not matches or not all(m.status == "passed" for m in matches):
                all_deps_passed = False
                break
        if all_deps_passed:
            hand_off_failures.append(
                {
                    "test": rec.name,
                    "id": rec.id,
                    "capability": rec.capability,
                    "depends_on": list(rec.depends_on),
                    "message": rec.message,
                }
            )

    if error is not None or total == 0:
        ok = False
    elif min_fcr is not None:
        ok = fcr >= min_fcr
    else:
        ok = True

    return FCRResult(
        ok=ok,
        total=total,
        passed=passed,
        failed=failed,
        skipped=skipped,
        pass_rate=pass_rate,
        fcr=fcr,
        resolved=resolved,
        solved_capabilities=solved_capabilities,
        total_capabilities=total_capabilities,
        capabilities=capabilities,
        hand_off_failures=hand_off_failures,
        tests=records,
        error=error,
        min_fcr=min_fcr,
    )


def run_fcr_tests(
    tests_path: str | Path,
    target_path: str | Path,
    *,
    min_fcr: float | None = None,
) -> FCRResult:
    """Execute capability-tagged unittest suite in an isolated subprocess."""
    tp = Path(tests_path).resolve()
    tgt = Path(target_path).resolve()
    if not tp.exists():
        raise FileNotFoundError(f"Tests path not found: {tp}")
    if not tgt.is_dir():
        raise FileNotFoundError(f"Target path directory not found: {tgt}")

    repo_root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, "-c", _SUBPROCESS_RUNNER, str(tp), str(tgt), str(repo_root)],
        capture_output=True,
        text=True,
        check=False,
    )

    payload: dict[str, Any] | None = None
    for line in proc.stdout.splitlines():
        if line.startswith(_RESULT_MARKER):
            payload = json.loads(line[len(_RESULT_MARKER) :])
            break

    if payload is None:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        return compute_fcr_report(
            [],
            min_fcr=min_fcr,
            error=f"Isolated test runner failed: {detail}",
        )

    if not payload.get("ok", False):
        return compute_fcr_report(
            [],
            min_fcr=min_fcr,
            error=payload.get("error") or "Unknown runner error",
        )

    records = [
        TestRecord(
            id=r["id"],
            name=r["name"],
            classname=r["classname"],
            status=r["status"],
            capability=r.get("capability"),
            kind=r.get("kind", "atomic"),
            depends_on=list(r.get("depends_on") or ()),
            message=r.get("message", ""),
        )
        for r in payload.get("records", [])
    ]
    error = None if records else f"No tests collected from {tp}"
    return compute_fcr_report(records, min_fcr=min_fcr, error=error)


def _lookup_manifest(
    manifest: dict[str, Any],
    classname: str,
    name: str,
) -> dict[str, Any]:
    candidates = [
        f"{classname}.{name}" if classname else name,
        name,
    ]
    if classname and "." in classname:
        candidates.insert(1, f"{classname.rsplit('.', 1)[-1]}.{name}")
    for key in candidates:
        if key in manifest and isinstance(manifest[key], dict):
            return manifest[key]
    return {}


def run_fcr_junit(
    junit_xml_path: str | Path,
    manifest_path: str | Path,
    *,
    min_fcr: float | None = None,
) -> FCRResult:
    """Compute FCR metrics from a JUnit XML report and capability manifest JSON."""
    xml_path = Path(junit_xml_path)
    man_path = Path(manifest_path)
    if not xml_path.is_file():
        raise FileNotFoundError(f"JUnit XML file not found: {xml_path}")
    if not man_path.is_file():
        raise FileNotFoundError(f"Manifest JSON file not found: {man_path}")

    manifest_data = json.loads(man_path.read_text(encoding="utf-8"))
    if not isinstance(manifest_data, dict):
        raise ValueError("Manifest JSON must be an object mapping test names to capability metadata")

    tree = ET.parse(xml_path)
    root = tree.getroot()

    records: list[TestRecord] = []
    for case in root.iter("testcase"):
        name = case.attrib.get("name", "")
        classname = case.attrib.get("classname", "")
        full_id = f"{classname}.{name}" if classname else name

        failure = case.find("failure")
        error_el = case.find("error")
        skipped_el = case.find("skipped")
        if error_el is not None:
            status = "error"
            message = error_el.attrib.get("message") or (error_el.text or "").strip().splitlines()[0] if (error_el.attrib.get("message") or (error_el.text or "").strip()) else ""
        elif failure is not None:
            status = "failed"
            message = failure.attrib.get("message") or (failure.text or "").strip().splitlines()[0] if (failure.attrib.get("message") or (failure.text or "").strip()) else ""
        elif skipped_el is not None:
            status = "skipped"
            message = skipped_el.attrib.get("message", "")
        else:
            status = "passed"
            message = ""

        meta = _lookup_manifest(manifest_data, classname, name)
        records.append(
            TestRecord(
                id=full_id,
                name=name,
                classname=classname,
                status=status,
                capability=meta.get("capability"),
                kind=meta.get("kind", "atomic"),
                depends_on=list(meta.get("depends_on") or ()),
                message=message,
            )
        )

    error = None if records else f"No <testcase> entries found in {xml_path}"
    return compute_fcr_report(records, min_fcr=min_fcr, error=error)


def format_fcr_report(result: FCRResult) -> str:
    """Format an FCRResult as a crisp human-readable report."""
    if result.error:
        return f"FCR Report: ERROR\n  {result.error}"

    gate = ""
    if result.min_fcr is not None:
        gate = f" [gate >= {result.min_fcr * 100:.1f}%: {'PASS' if result.ok else 'FAIL'}]"

    lines = [
        f"FCR Report:{gate}",
        f"  Pass Rate : {result.passed}/{result.total} ({result.pass_rate * 100:.1f}%)",
        f"  FCR       : {result.solved_capabilities}/{result.total_capabilities} ({result.fcr * 100:.1f}%)",
        f"  Resolved  : {result.resolved}",
    ]

    if result.capabilities:
        lines.append("")
        lines.append("Per-Capability Breakdown:")
        lines.append(f"  {'Cap':<8} {'Passed':<10} {'Status':<8} Failing Tests")
        for cap_id, info in result.capabilities.items():
            status = "SOLVED" if info["solved"] else "FAILED"
            ratio = f"{info['passed']}/{info['total']}"
            failing = ", ".join(info["failing_tests"]) if info["failing_tests"] else "-"
            lines.append(f"  {cap_id:<8} {ratio:<10} {status:<8} {failing}")

    lines.append("")
    if result.hand_off_failures:
        lines.append(f"Hand-Off Failures ({len(result.hand_off_failures)}):")
        for hf in result.hand_off_failures:
            deps = ", ".join(hf["depends_on"])
            lines.append(
                f"  - [{hf.get('capability') or '?'}] {hf['test']} "
                f"(all atomic deps passed: {deps})"
            )
            if hf.get("message"):
                lines.append(f"      {hf['message']}")
    else:
        lines.append("Hand-Off Failures (0): none")

    return "\n".join(lines)
