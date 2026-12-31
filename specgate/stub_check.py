"""Solvability and non-triviality gate for spec-gate test suites."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from specgate.fcr import FCRResult, run_fcr_tests


@dataclass
class StubCheckResult:
    """Structured result from stub non-triviality and optional ref solvability checks."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    stub_report: FCRResult | None = None
    ref_report: FCRResult | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "stub": self.stub_report.to_dict() if self.stub_report is not None else None,
            "reference": self.ref_report.to_dict() if self.ref_report is not None else None,
        }


def check_stub_and_reference(
    tests_path: str | Path,
    stub_path: str | Path,
    *,
    ref_path: str | Path | None = None,
    spec_path: str | Path | None = None,
) -> StubCheckResult:
    """Verify 0% pass rate on stub (non-triviality) and optional 100% pass rate on ref (solvability)."""
    if spec_path is not None and not Path(spec_path).is_file():
        raise FileNotFoundError(f"Spec file not found: {spec_path}")

    errors: list[str] = []

    stub_report = run_fcr_tests(tests_path, stub_path)
    if stub_report.error:
        errors.append(f"Stub run failed: {stub_report.error}")
    elif stub_report.total == 0:
        errors.append("Stub run collected 0 tests (expected total_tests > 0)")
    else:
        passing_on_stub = [t.name for t in stub_report.tests if t.status == "passed"]
        if passing_on_stub:
            errors.append(
                f"Non-triviality failed: {len(passing_on_stub)}/{stub_report.total} test(s) passed on stub: "
                f"{', '.join(passing_on_stub)}"
            )
        skipped_on_stub = [t.name for t in stub_report.tests if t.status == "skipped"]
        if skipped_on_stub:
            errors.append(
                f"Non-triviality failed: {len(skipped_on_stub)}/{stub_report.total} test(s) skipped on stub: "
                f"{', '.join(skipped_on_stub)}"
            )

    ref_report: FCRResult | None = None
    if ref_path is not None:
        ref_report = run_fcr_tests(tests_path, ref_path)
        if ref_report.error:
            errors.append(f"Reference run failed: {ref_report.error}")
        elif ref_report.total == 0:
            errors.append("Reference run collected 0 tests (expected total_tests > 0)")
        else:
            non_passing_on_ref = [t.name for t in ref_report.tests if t.status != "passed"]
            if non_passing_on_ref:
                errors.append(
                    f"Solvability failed: {len(non_passing_on_ref)}/{ref_report.total} test(s) failed on reference: "
                    f"{', '.join(non_passing_on_ref)}"
                )

    return StubCheckResult(
        ok=len(errors) == 0,
        errors=errors,
        stub_report=stub_report,
        ref_report=ref_report,
    )


def format_stub_check_result(result: StubCheckResult) -> str:
    """Format a StubCheckResult as a concise human-readable report."""
    status = "PASS" if result.ok else "FAIL"
    lines = [f"Stub Check: {status}"]
    if result.stub_report is not None:
        lines.append(
            f"  Stub      : {result.stub_report.passed}/{result.stub_report.total} passed "
            f"(expected 0/{result.stub_report.total})"
        )
    if result.ref_report is not None:
        lines.append(
            f"  Reference : {result.ref_report.passed}/{result.ref_report.total} passed "
            f"(expected {result.ref_report.total}/{result.ref_report.total})"
        )
    if result.errors:
        lines.append("Errors:")
        for err in result.errors:
            lines.append(f"  - {err}")
    return "\n".join(lines)
