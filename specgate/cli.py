"""Command-line interface for spec-gate."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys

from specgate.api_audit import audit_tests, format_audit_result
from specgate.fcr import format_fcr_report, run_fcr_junit, run_fcr_tests
from specgate.spec_lint import format_lint_result, lint_spec_file
from specgate.stub_check import check_stub_and_reference, format_stub_check_result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="specgate",
        description="Spec-Driven Evaluation Gate (lint, audit, stub-check, fcr)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_lint = sub.add_parser("lint", help="Validate an 8-part EARS spec.md file.")
    p_lint.add_argument("spec", help="Path to spec.md")
    p_lint.add_argument("--json", action="store_true", help="Emit JSON output")

    p_audit = sub.add_parser("audit", help="AST-audit black-box test file(s) against spec Public API.")
    p_audit.add_argument("spec", help="Path to spec.md")
    p_audit.add_argument("tests", help="Path to test .py file or directory")
    p_audit.add_argument("--json", action="store_true", help="Emit JSON output")

    p_stub = sub.add_parser("stub-check", help="Verify stub non-triviality (0%) and optional ref solvability (100%).")
    p_stub.add_argument("--spec", required=True, help="Path to spec.md")
    p_stub.add_argument("--tests", required=True, help="Path to test .py file or directory")
    p_stub.add_argument("--stub-path", required=True, help="Directory containing stub module")
    p_stub.add_argument("--ref-path", default=None, help="Directory containing reference module")
    p_stub.add_argument("--json", action="store_true", help="Emit JSON output")

    p_fcr = sub.add_parser("fcr", help="Compute capability-level FCR from unittest suite or JUnit XML.")
    p_fcr.add_argument("--tests", default=None, help="Path to capability-tagged test .py file or directory")
    p_fcr.add_argument("--target-path", default=None, help="Directory containing target implementation")
    p_fcr.add_argument("--junit-xml", default=None, help="Path to JUnit XML report")
    p_fcr.add_argument("--manifest", default=None, help="Path to JSON manifest mapping tests to capabilities")
    p_fcr.add_argument("--min-fcr", type=float, default=None, help="Minimum required FCR in [0.0, 1.0]")
    p_fcr.add_argument("--json", action="store_true", help="Emit JSON output")

    return parser


def _cmd_lint(args: argparse.Namespace) -> int:
    result = lint_spec_file(args.spec)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_lint_result(result))
    return 0 if result.ok else 1


def _cmd_audit(args: argparse.Namespace) -> int:
    result = audit_tests(args.spec, args.tests)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_audit_result(result))
    return 0 if result.ok else 1


def _cmd_stub_check(args: argparse.Namespace) -> int:
    result = check_stub_and_reference(
        args.tests,
        args.stub_path,
        ref_path=args.ref_path,
        spec_path=args.spec,
    )
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_stub_check_result(result))
    return 0 if result.ok else 1


def _cmd_fcr(args: argparse.Namespace) -> int:
    has_live = args.tests is not None or args.target_path is not None
    has_junit = args.junit_xml is not None or args.manifest is not None

    if has_live and has_junit:
        print("Error: specify either (--tests and --target-path) or (--junit-xml and --manifest), not both.", file=sys.stderr)
        return 2
    if not has_live and not has_junit:
        print("Error: specify either (--tests and --target-path) or (--junit-xml and --manifest).", file=sys.stderr)
        return 2
    if has_live and (args.tests is None or args.target_path is None):
        print("Error: --tests and --target-path must be provided together.", file=sys.stderr)
        return 2
    if has_junit and (args.junit_xml is None or args.manifest is None):
        print("Error: --junit-xml and --manifest must be provided together.", file=sys.stderr)
        return 2

    if args.min_fcr is not None and not (0.0 <= args.min_fcr <= 1.0):
        print("Error: --min-fcr must be between 0.0 and 1.0.", file=sys.stderr)
        return 2

    if has_live:
        result = run_fcr_tests(args.tests, args.target_path, min_fcr=args.min_fcr)
    else:
        result = run_fcr_junit(args.junit_xml, args.manifest, min_fcr=args.min_fcr)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_fcr_report(result))
    return 0 if result.ok else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else 2

    try:
        if args.command == "lint":
            return _cmd_lint(args)
        if args.command == "audit":
            return _cmd_audit(args)
        if args.command == "stub-check":
            return _cmd_stub_check(args)
        if args.command == "fcr":
            return _cmd_fcr(args)
        print(f"Error: unknown command {args.command!r}", file=sys.stderr)
        return 2
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
