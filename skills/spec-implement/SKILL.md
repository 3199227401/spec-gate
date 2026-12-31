---
name: spec-implement
description: Implement code from an 8-part EARS spec.md with full-spec reading, exact public API locking, capability-by-capability implementation, and cross-view hand-off verification. Use when asked to implement a spec, build a module from spec.md, or fix failing capabilities without drifting from the contract.
---

# Spec Implement

Implement `spec.md` faithfully without missing cross-section constraints, public signatures, or edge-case guards. Grounded in SpecBench (`arXiv:2612.13254v1`), where agents start editing code after only **7–19%** of tool calls, miss cross-section rules, and produce **36/91** zero-score runs from public interface mismatches.

## Reference Routing

| Open when you need to... | Read |
| --- | --- |
| verify state hand-offs, cross-view agreement, edge-case guards, and multi-call-path consistency before finalizing | `references/handoff-checklist.md` |

## Workflow

1. **Read the entire `spec.md` before writing any code.** Read in small sequential slices so no section is truncated or skimmed. Do not start editing after reading only `Product Overview` or `Public API`. Extract:
   - Exact module/class/function/exception signatures from `## Public API`
   - All capability IDs (`C01`, `C02`, ...) and their boundary/error rules
   - `## State Model`, `## Error Handling`, and every item in `## Cross-View Invariants`
   - Any explicit spec-over-upstream mutations (do not code from memory of a known library)
2. **Lock the Public API surface first.** Create the module skeleton with exact public names, parameter names, defaults, return types, and exception hierarchy. Verify every import path matches `## Public API` verbatim (59/91 zero-score runs in SpecBench occurred in Rust/Java, with signature mismatches as the #1 cause).
3. **Implement capability-by-capability.** Build `C01`, then `C02`, ..., checking off every normal case, boundary value (21.2% of unimplemented requirements in SpecBench), and invalid-input/error path (38.0% of unimplemented requirements).
4. **Re-read invariants at every hand-off.** Whenever a capability reads or mutates state written by another capability, or exposes the same operation through a second view (e.g., CLI + API), re-read `## State Model`, `## Error Handling`, and `## Cross-View Invariants` and walk through `references/handoff-checklist.md`.
5. **Handle failure atomicity explicitly.** Ensure validation runs before mutating state and that aborted/failed multi-step operations never leave partial writes.
6. **Report omissions honestly — never submit silently.** Do not ship stubbed branches, swallowed exceptions, or skipped invariants silently (the SpecBench `doit-runner` failure pattern, where 1,771/1,800 runs self-submitted despite failing requirements). If blocked or a requirement is ambiguous, surface the exact capability ID and gap explicitly.
7. **Hand off to independent verification.** When implementation is ready, do NOT rely solely on self-written tests (79.2% of SpecBench runs pass 100% of their own tests while mean FCR is 60% vs 59% overall). Use `spec-verify` (in a clean context that has not read your source code) and `fcr-gate`:
   ```bash
   python -m specgate fcr --tests <tests.py> --target-path <dir> --min-fcr 1.0
   ```

## Hard Rules

- **Zero premature edits**: finish reading all 8 sections of `spec.md` before creating or editing implementation files.
- **Exact signatures**: never rename, drop, or reorder public symbols, parameters, defaults, or exception classes.
- **No silent partial work**: every capability error path and invariant must be implemented or explicitly reported as incomplete.
- **Shared validation**: when multiple views (e.g., API and CLI) enforce the same rule, route both through the same validation/error logic so invariants cannot drift.
- **No memory coding**: when the spec mutates upstream library behavior, follow the spec literally.

## Output Checklist

- [ ] Entire `spec.md` read in full before first edit
- [ ] All `## Public API` symbols match exact names, signatures, and exceptions
- [ ] Every capability (`C01`, `C02`, ...) implements normal, boundary, and error paths
- [ ] Every item in `references/handoff-checklist.md` verified against `## Cross-View Invariants`
- [ ] Known omissions (if any) reported explicitly by capability ID — never hidden
