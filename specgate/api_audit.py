"""AST-based black-box test auditor against a spec's Public API section."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import keyword
from pathlib import Path
import re
import sys
from typing import Any

from specgate import VALID_KINDS
from specgate.spec_lint import _extract_h2_sections, _iter_annotated_lines, FENCE_RE

FROM_IMPORT_RE = re.compile(
    r"^\s*from\s+([A-Za-z_][A-Za-z0-9_.]*)\s+import\s+(.+?)\s*$",
    re.MULTILINE,
)
PLAIN_IMPORT_RE = re.compile(
    r"^\s*import\s+([A-Za-z_][A-Za-z0-9_.]*(?:\s+as\s+[A-Za-z_][A-Za-z0-9_]*)?(?:\s*,\s*[A-Za-z_][A-Za-z0-9_.]*(?:\s+as\s+[A-Za-z_][A-Za-z0-9_]*)?)*)\s*$",
    re.MULTILINE,
)
BACKTICK_IDENT_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)`")

STDLIB_MODULES: frozenset[str] = getattr(sys, "stdlib_module_names", frozenset())
ALLOWED_INFRA_MODULES: frozenset[str] = frozenset({"unittest", "specgate", "__future__"})


@dataclass
class PublicAPISurface:
    """Declared public modules and symbols extracted from ## Public API."""

    modules: set[str] = field(default_factory=set)
    symbols: set[str] = field(default_factory=set)
    module_symbols: dict[str, set[str]] = field(default_factory=dict)


@dataclass
class AuditResult:
    """Structured result from auditing black-box tests."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    test_count: int = 0
    capability_map: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "test_count": self.test_count,
            "capability_map": {k: dict(v) for k, v in self.capability_map.items()},
        }


def _parse_import_statement_text(text: str, surface: PublicAPISurface) -> None:
    """Extract module and symbol names from Python import statements in text."""
    # Collapse parenthesized multi-line `from x import (\n a, b,\n)` blocks.
    normalized = re.sub(
        r"from\s+([A-Za-z_][A-Za-z0-9_.]*)\s+import\s*\(([^)]*)\)",
        lambda m: f"from {m.group(1)} import {' '.join(m.group(2).splitlines())}",
        text,
        flags=re.DOTALL,
    )

    for match in FROM_IMPORT_RE.finditer(normalized):
        mod = match.group(1).strip()
        raw_names = match.group(2).strip()
        surface.modules.add(mod)
        syms = surface.module_symbols.setdefault(mod, set())
        for part in raw_names.split(","):
            token = part.strip()
            if not token or token == "*":
                continue
            name = token.split(" as ", 1)[0].strip()
            if name.isidentifier():
                syms.add(name)
                surface.symbols.add(name)

    for match in PLAIN_IMPORT_RE.finditer(normalized):
        raw_mods = match.group(1).strip()
        for part in raw_mods.split(","):
            token = part.strip()
            if not token:
                continue
            mod = token.split(" as ", 1)[0].strip()
            if mod:
                surface.modules.add(mod)


def extract_public_api(spec_text: str) -> PublicAPISurface:
    """Parse ## Public API section of spec markdown into a PublicAPISurface."""
    surface = PublicAPISurface()
    annotated = _iter_annotated_lines(spec_text)
    sections = _extract_h2_sections(annotated)
    api_lines = sections.get("public api", [])
    if not api_lines:
        return surface

    code_lines: list[str] = []
    prose_lines: list[str] = []
    for _, raw, in_fence in api_lines:
        if in_fence:
            if not FENCE_RE.match(raw.strip()):
                code_lines.append(raw)
        else:
            prose_lines.append(raw)

    if code_lines:
        _parse_import_statement_text("\n".join(code_lines), surface)

    prose_text = "\n".join(prose_lines)
    _parse_import_statement_text(prose_text, surface)

    for ident in BACKTICK_IDENT_RE.findall(prose_text):
        if keyword.iskeyword(ident):
            continue
        if "." in ident:
            parts = ident.split(".")
            if all(p.isidentifier() for p in parts):
                # Do not register internal/private names as public.
                if not any(p.startswith("_") for p in parts):
                    surface.symbols.add(parts[-1])
        elif ident.isidentifier() and not ident.startswith("_"):
            surface.symbols.add(ident)

    return surface


def _is_infra_module(mod_name: str) -> bool:
    root = mod_name.split(".", 1)[0]
    return root in STDLIB_MODULES or root in ALLOWED_INFRA_MODULES


def _is_declared_submodule_violation(mod_name: str, declared_modules: set[str]) -> str | None:
    """Return the declared parent module if mod_name is an undeclared submodule."""
    if not mod_name or "." not in mod_name or mod_name in declared_modules:
        return None
    parts = mod_name.split(".")
    for i in range(1, len(parts)):
        prefix = ".".join(parts[:i])
        if prefix in declared_modules:
            return prefix
    return None


def _extract_capability_decorator(
    func_node: ast.FunctionDef | ast.AsyncFunctionDef,
    file_label: str,
    qualname: str,
    errors: list[str],
) -> dict[str, Any] | None:
    """Validate and extract @capability(...) metadata from a test function node."""
    cap_call: ast.Call | None = None
    for dec in func_node.decorator_list:
        if isinstance(dec, ast.Call):
            target = dec.func
            if (isinstance(target, ast.Name) and target.id == "capability") or (
                isinstance(target, ast.Attribute) and target.attr == "capability"
            ):
                cap_call = dec
                break
        elif (isinstance(dec, ast.Name) and dec.id == "capability") or (
            isinstance(dec, ast.Attribute) and dec.attr == "capability"
        ):
            errors.append(
                f"{file_label}:{func_node.lineno}: test '{qualname}' uses @capability without arguments"
            )
            return None

    if cap_call is None:
        errors.append(
            f"{file_label}:{func_node.lineno}: test '{qualname}' is missing @capability(...) decorator"
        )
        return None

    cap_id: str | None = None
    if cap_call.args:
        arg0 = cap_call.args[0]
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str) and arg0.value.strip():
            cap_id = arg0.value.strip()
        else:
            errors.append(
                f"{file_label}:{func_node.lineno}: test '{qualname}' @capability cap_id must be a non-empty string literal"
            )
            return None

    kind = "atomic"
    depends_on: list[str] = []

    for kw in cap_call.keywords:
        if kw.arg == "cap_id":
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str) and kw.value.value.strip():
                cap_id = kw.value.value.strip()
            else:
                errors.append(
                    f"{file_label}:{func_node.lineno}: test '{qualname}' @capability cap_id must be a non-empty string literal"
                )
                return None
        elif kw.arg == "kind":
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                kind = kw.value.value
            else:
                errors.append(
                    f"{file_label}:{func_node.lineno}: test '{qualname}' @capability kind must be a string literal"
                )
                return None
        elif kw.arg == "depends_on":
            if isinstance(kw.value, (ast.Tuple, ast.List)):
                for elt in kw.value.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        depends_on.append(elt.value)
                    else:
                        errors.append(
                            f"{file_label}:{func_node.lineno}: test '{qualname}' depends_on entries must be string literals"
                        )
                        return None
            else:
                errors.append(
                    f"{file_label}:{func_node.lineno}: test '{qualname}' depends_on must be a tuple or list literal"
                )
                return None

    if not cap_id:
        errors.append(
            f"{file_label}:{func_node.lineno}: test '{qualname}' @capability is missing cap_id"
        )
        return None

    if kind not in VALID_KINDS:
        errors.append(
            f"{file_label}:{func_node.lineno}: test '{qualname}' has invalid capability kind {kind!r}; "
            f"expected one of {sorted(VALID_KINDS)}"
        )
        return None

    return {
        "capability": cap_id,
        "kind": kind,
        "depends_on": depends_on,
    }


def _audit_single_file(
    py_path: Path,
    surface: PublicAPISurface,
    errors: list[str],
    capability_map: dict[str, dict[str, Any]],
) -> int:
    """Audit one Python test file and return number of test_* defs discovered."""
    source = py_path.read_text(encoding="utf-8")
    file_label = str(py_path)
    try:
        tree = ast.parse(source, filename=file_label)
    except SyntaxError as exc:
        errors.append(f"{file_label}:{exc.lineno}: SyntaxError: {exc.msg}")
        return 0

    declared_modules = surface.modules
    module_symbols = surface.module_symbols
    declared_symbols = surface.symbols

    class _Auditor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.class_stack: list[str] = []
            self.test_count = 0

        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                mod = alias.name
                parts = mod.split(".")
                if any(p.startswith("_") for p in parts) and mod != "__future__":
                    errors.append(
                        f"{file_label}:{node.lineno}: private import '{mod}' is disallowed in black-box tests"
                    )
                    continue
                parent = _is_declared_submodule_violation(mod, declared_modules)
                if parent is not None:
                    errors.append(
                        f"{file_label}:{node.lineno}: undeclared submodule import '{mod}' "
                        f"under declared module '{parent}'"
                    )
                    continue
                if _is_infra_module(mod):
                    continue
            self.generic_visit(node)

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            if node.level and node.level > 0:
                errors.append(
                    f"{file_label}:{node.lineno}: relative import is disallowed in black-box tests"
                )
                return

            mod = node.module or ""
            is_future = mod == "__future__"
            parts = mod.split(".") if mod else []

            if not is_future and any(p.startswith("_") for p in parts):
                errors.append(
                    f"{file_label}:{node.lineno}: import from private module '{mod}' is disallowed in black-box tests"
                )

            parent = _is_declared_submodule_violation(mod, declared_modules)
            if parent is not None:
                errors.append(
                    f"{file_label}:{node.lineno}: import from undeclared submodule '{mod}' "
                    f"under declared module '{parent}'"
                )

            is_declared_mod = mod in declared_modules
            is_infra = _is_infra_module(mod) if mod else False

            for alias in node.names:
                name = alias.name
                if name == "*":
                    if not is_infra:
                        errors.append(
                            f"{file_label}:{node.lineno}: wildcard import from '{mod}' is disallowed in black-box tests"
                        )
                    continue
                if not is_future and name.startswith("_"):
                    errors.append(
                        f"{file_label}:{node.lineno}: private symbol import '{name}' from '{mod}' is disallowed"
                    )
                    continue
                if is_declared_mod and not is_infra:
                    allowed_for_mod = module_symbols.get(mod)
                    if allowed_for_mod:
                        if name not in allowed_for_mod:
                            errors.append(
                                f"{file_label}:{node.lineno}: symbol '{name}' from '{mod}' is not declared in ## Public API"
                            )
                    elif declared_symbols and name not in declared_symbols:
                        errors.append(
                            f"{file_label}:{node.lineno}: symbol '{name}' from '{mod}' is not declared in ## Public API"
                        )

            self.generic_visit(node)

        def visit_Attribute(self, node: ast.Attribute) -> None:
            if node.attr.startswith("_"):
                if not (isinstance(node.value, ast.Name) and node.value.id in {"self", "cls"}):
                    errors.append(
                        f"{file_label}:{node.lineno}: private attribute access '.{node.attr}' "
                        f"on non-self/non-cls receiver is disallowed"
                    )
            self.generic_visit(node)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            self.class_stack.append(node.name)
            self.generic_visit(node)
            self.class_stack.pop()

        def _handle_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            if node.name.startswith("test_"):
                self.test_count += 1
                qualname = f"{'.'.join(self.class_stack)}.{node.name}" if self.class_stack else node.name
                meta = _extract_capability_decorator(node, file_label, qualname, errors)
                if meta is not None:
                    capability_map[qualname] = meta
            self.generic_visit(node)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._handle_func(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._handle_func(node)

    auditor = _Auditor()
    auditor.visit(tree)
    return auditor.test_count


def _collect_test_files(tests_path: Path) -> list[Path]:
    if tests_path.is_file():
        return [tests_path]
    if tests_path.is_dir():
        return sorted(tests_path.rglob("test*.py"))
    raise FileNotFoundError(f"Tests path not found: {tests_path}")


def audit_tests(spec_path: str | Path, tests_path: str | Path) -> AuditResult:
    """Audit black-box test file(s) against spec.md's ## Public API."""
    sp = Path(spec_path)
    tp = Path(tests_path)
    if not sp.is_file():
        raise FileNotFoundError(f"Spec file not found: {sp}")
    test_files = _collect_test_files(tp)
    if not test_files:
        return AuditResult(
            ok=False,
            errors=[f"No test*.py files found under {tp}"],
            test_count=0,
            capability_map={},
        )

    surface = extract_public_api(sp.read_text(encoding="utf-8"))
    errors: list[str] = []
    capability_map: dict[str, dict[str, Any]] = {}
    total_tests = 0

    for py_file in test_files:
        total_tests += _audit_single_file(py_file, surface, errors, capability_map)

    if total_tests == 0:
        errors.append(f"No test_* functions or methods found in {tp}")

    return AuditResult(
        ok=len(errors) == 0,
        errors=errors,
        test_count=total_tests,
        capability_map=capability_map,
    )


def format_audit_result(result: AuditResult) -> str:
    """Format an AuditResult as a concise human-readable report."""
    status = "PASS" if result.ok else "FAIL"
    caps = sorted({meta["capability"] for meta in result.capability_map.values()})
    lines = [
        f"API Audit: {status} ({len(result.errors)} errors, {result.test_count} tests, "
        f"{len(caps)} capabilities: {', '.join(caps) or 'none'})",
    ]
    if result.errors:
        lines.append("Violations:")
        for err in result.errors:
            lines.append(f"  - {err}")
    return "\n".join(lines)
