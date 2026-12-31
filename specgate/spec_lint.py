"""Linter for 8-part EARS specification documents."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

REQUIRED_SECTIONS: tuple[str, ...] = (
    "Product Overview",
    "Non-Goals",
    "Example Workflows",
    "Capabilities",
    "State Model",
    "Error Handling",
    "Cross-View Invariants",
    "Public API",
)

REQUIREMENT_SECTIONS: frozenset[str] = frozenset(
    {
        "capabilities",
        "state model",
        "error handling",
        "cross-view invariants",
    }
)

VAGUE_MODAL_RE = re.compile(r"\b(can|may|should|typically|in most cases)\b", re.IGNORECASE)
NORMATIVE_VERB_RE = re.compile(r"\b(must|shall|returns|raises)\b", re.IGNORECASE)
INTERNAL_PHRASE_RE = re.compile(
    r"\b(internal algorithm|private helper|file layout|repr formatting)\b",
    re.IGNORECASE,
)

H2_RE = re.compile(r"^##\s+(.+?)\s*$")
H3_RE = re.compile(r"^###\s+(.+?)\s*$")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\S")
CAP_ID_RE = re.compile(r"^C\d+\b", re.IGNORECASE)


@dataclass
class LintResult:
    """Structured result from linting a spec.md file."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "stats": dict(self.stats),
        }


def _strip_inline_code(line: str) -> str:
    """Replace inline markdown code spans with spaces to preserve positions."""
    result: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            tick_len = j - i
            close_marker = "`" * tick_len
            close_idx = line.find(close_marker, j)
            if close_idx != -1:
                result.append(" ")
                i = close_idx + tick_len
                continue
        result.append(line[i])
        i += 1
    return "".join(result)


def _iter_annotated_lines(text: str) -> list[tuple[int, str, bool]]:
    """Return list of (1-based line number, raw line, is_inside_fence)."""
    lines: list[tuple[int, str, bool]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for lineno, raw in enumerate(text.splitlines(), start=1):
        fence_match = FENCE_RE.match(raw.strip())
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                lines.append((lineno, raw, True))
                continue
            elif marker[0] == fence_char and len(marker) >= fence_len and not fence_match.group(2).strip():
                lines.append((lineno, raw, True))
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        lines.append((lineno, raw, in_fence))
    return lines


def _extract_h2_sections(annotated: list[tuple[int, str, bool]]) -> dict[str, list[tuple[int, str, bool]]]:
    """Group annotated lines by lowercased H2 heading title."""
    sections: dict[str, list[tuple[int, str, bool]]] = {}
    current: str | None = None
    for entry in annotated:
        _, raw, in_fence = entry
        if not in_fence:
            h2 = H2_RE.match(raw)
            if h2:
                title = h2.group(1).strip().lower()
                current = title
                sections.setdefault(current, [])
                continue
        if current is not None:
            sections[current].append(entry)
    return sections


def _extract_h3_subsections(section_lines: list[tuple[int, str, bool]]) -> list[tuple[str, int, list[tuple[int, str, bool]]]]:
    """Extract (title, heading_lineno, body_lines) tuples for H3 subsections."""
    subs: list[tuple[str, int, list[tuple[int, str, bool]]]] = []
    current_title: str | None = None
    current_lineno = 0
    current_body: list[tuple[int, str, bool]] = []

    for entry in section_lines:
        lineno, raw, in_fence = entry
        if not in_fence:
            h3 = H3_RE.match(raw)
            if h3:
                if current_title is not None:
                    subs.append((current_title, current_lineno, current_body))
                current_title = h3.group(1).strip()
                current_lineno = lineno
                current_body = []
                continue
        if current_title is not None:
            current_body.append(entry)

    if current_title is not None:
        subs.append((current_title, current_lineno, current_body))
    return subs


def _count_list_items(section_lines: list[tuple[int, str, bool]]) -> int:
    return sum(1 for _, raw, in_fence in section_lines if not in_fence and LIST_ITEM_RE.match(raw))


def _has_nonempty_fenced_block(section_lines: list[tuple[int, str, bool]]) -> bool:
    for _, raw, in_fence in section_lines:
        if in_fence:
            stripped = raw.strip()
            if stripped and not FENCE_RE.match(stripped):
                return True
    return False


def _has_bulleted_symbol_declaration(section_lines: list[tuple[int, str, bool]]) -> bool:
    for _, raw, in_fence in section_lines:
        if not in_fence and re.match(r"^\s*[-*+]\s+.*`[^`]+`", raw):
            return True
    return False


def lint_spec_text(text: str, source: str = "<string>") -> LintResult:
    """Validate EARS spec markdown text and return a LintResult."""
    errors: list[str] = []
    warnings: list[str] = []

    annotated = _iter_annotated_lines(text)
    sections = _extract_h2_sections(annotated)

    missing_sections: list[str] = []
    for req in REQUIRED_SECTIONS:
        if req.lower() not in sections:
            missing_sections.append(req)
            errors.append(f"Missing required section: ## {req}")

    # Example Workflows check (>=2 ### subsections or >=2 list items)
    workflow_subsections = 0
    workflow_items = 0
    if "example workflows" in sections:
        wf_lines = sections["example workflows"]
        workflow_subsections = len(_extract_h3_subsections(wf_lines))
        workflow_items = _count_list_items(wf_lines)
        if max(workflow_subsections, workflow_items) < 2:
            errors.append(
                f"Section '## Example Workflows' requires at least 2 ### subsections or list items "
                f"(found {workflow_subsections} subsections, {workflow_items} list items)"
            )

    # Capabilities check (>=2 C01/C02... subsections, each with normative verb)
    capability_count = 0
    capability_ids: list[str] = []
    if "capabilities" in sections:
        cap_lines = sections["capabilities"]
        subs = _extract_h3_subsections(cap_lines)
        cap_subs = [sub for sub in subs if CAP_ID_RE.match(sub[0])]
        capability_count = len(cap_subs)
        capability_ids = [sub[0].split()[0].rstrip(":") for sub in cap_subs]
        if capability_count < 2:
            errors.append(
                f"Section '## Capabilities' requires at least 2 C01/C02... ### subsections "
                f"(found {capability_count})"
            )
        for title, lineno, body in cap_subs:
            prose_chunks = [
                _strip_inline_code(raw)
                for _, raw, in_fence in body
                if not in_fence
            ]
            combined = "\n".join(prose_chunks)
            if not NORMATIVE_VERB_RE.search(combined):
                errors.append(
                    f"Capability '### {title}' (line {lineno}) lacks a normative verb "
                    f"(must, shall, returns, or raises)"
                )

    # Cross-View Invariants check (>=5 numbered or bulleted items)
    invariant_count = 0
    if "cross-view invariants" in sections:
        invariant_count = _count_list_items(sections["cross-view invariants"])
        if invariant_count < 5:
            errors.append(
                f"Section '## Cross-View Invariants' requires at least 5 numbered or bulleted items "
                f"(found {invariant_count})"
            )

    # Public API check (fenced code block or bulleted symbol declarations)
    has_public_api_decl = False
    if "public api" in sections:
        api_lines = sections["public api"]
        has_public_api_decl = _has_nonempty_fenced_block(api_lines) or _has_bulleted_symbol_declaration(api_lines)
        if not has_public_api_decl:
            errors.append(
                "Section '## Public API' must contain a fenced code block or bulleted symbol declarations"
            )

    # Requirement-section prose checks (skipping fenced code blocks & inline code spans)
    vague_count = 0
    internal_warning_count = 0
    for sec_key in sorted(REQUIREMENT_SECTIONS):
        if sec_key not in sections:
            continue
        for lineno, raw, in_fence in sections[sec_key]:
            if in_fence:
                continue
            cleaned = _strip_inline_code(raw)
            for match in VAGUE_MODAL_RE.finditer(cleaned):
                vague_count += 1
                errors.append(
                    f"Line {lineno} [{sec_key}]: vague modal verb {match.group(0)!r} is disallowed in requirement sections"
                )
            for match in INTERNAL_PHRASE_RE.finditer(cleaned):
                internal_warning_count += 1
                warnings.append(
                    f"Line {lineno} [{sec_key}]: leaked internal design phrase {match.group(0)!r}"
                )

    stats: dict[str, Any] = {
        "source": source,
        "sections_found": len(REQUIRED_SECTIONS) - len(missing_sections),
        "sections_required": len(REQUIRED_SECTIONS),
        "missing_sections": missing_sections,
        "workflow_subsections": workflow_subsections,
        "workflow_items": workflow_items,
        "capability_count": capability_count,
        "capability_ids": capability_ids,
        "invariant_count": invariant_count,
        "has_public_api_declaration": has_public_api_decl,
        "vague_modal_errors": vague_count,
        "internal_design_warnings": internal_warning_count,
    }
    return LintResult(
        ok=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        stats=stats,
    )


def lint_spec_file(path: str | Path) -> LintResult:
    """Read and lint a spec.md file from disk."""
    spec_path = Path(path)
    if not spec_path.is_file():
        raise FileNotFoundError(f"Spec file not found: {spec_path}")
    text = spec_path.read_text(encoding="utf-8")
    return lint_spec_text(text, source=str(spec_path))


def format_lint_result(result: LintResult) -> str:
    """Format a LintResult as a concise human-readable report."""
    status = "PASS" if result.ok else "FAIL"
    lines = [
        f"Spec Lint: {status} ({len(result.errors)} errors, {len(result.warnings)} warnings)",
        f"  Sections: {result.stats.get('sections_found', 0)}/{result.stats.get('sections_required', 8)}",
        f"  Capabilities: {result.stats.get('capability_count', 0)} "
        f"({', '.join(result.stats.get('capability_ids', [])) or 'none'})",
        f"  Cross-View Invariants: {result.stats.get('invariant_count', 0)}",
    ]
    if result.errors:
        lines.append("Errors:")
        for err in result.errors:
            lines.append(f"  - {err}")
    if result.warnings:
        lines.append("Warnings:")
        for warn in result.warnings:
            lines.append(f"  - {warn}")
    return "\n".join(lines)
