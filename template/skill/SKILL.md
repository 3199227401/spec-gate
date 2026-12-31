---
name: skill
description: Starter Open Agent Skills template. Copy this folder, rename both the directory and the `name` field to a unique kebab-case identifier, and replace the body with concise, trigger-ready workflow instructions.
---

# Starter Skill

Replace this title and overview with the exact outcome this skill produces and the single sentence explaining when an agent should load it.

## When to Use

- Trigger when the user asks for `<specific task or artifact>`.
- Do not trigger when `<adjacent out-of-scope task>`.

## Workflow

1. Inspect the minimal required input file(s) before taking action.
2. Execute the deterministic steps for this skill:
   - Step A: `<concrete action and expected output>`.
   - Step B: `<concrete action and expected output>`.
3. Verify the result with an explicit command and exit code check:
   ```text
   python -m specgate <subcommand> <args>
   ```

## Guardrails

- Keep this `SKILL.md` concise; move lengthy checklists, taxonomies, or examples into `references/*.md` and link them only where needed.
- Ensure `name` matches the containing folder name in kebab-case and `description` states both capability and trigger condition.
- Never reference missing files; verify every relative path before committing.

## References

- Add supporting documents under `references/` when needed and link them from here (for example, `references/checklist.md`).
