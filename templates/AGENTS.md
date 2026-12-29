# AGENTS.md

At the start of every session, read `.sessions/handoff.md` before doing anything. Update it after each plan task and before you stop: tick the checklist, then rewrite where you stopped.

This project uses the `agent-workflow` skills in `.agents/skills/` and agents in `.codex/agents/`. Before any feature, bug fix, test, refactor, review or document, use the `workflow` skill to pick the workflow, or pick one from the list below.

If the project has `.code-review-graph/`, use the code-review-graph MCP tools to find code, callers and the blast radius of a change before reading many files. The graph updates after each commit, so the source wins where they differ.

## Rules for every session

- Read `.sessions/handoff.md` first; update it after each plan task and before you stop.
- No code before a failing test, except for docs-only work.
- Make the smallest change that passes; add nothing that was not asked for.
- Before you say done, run `.workflow/run_tests.py` and show its output.
- Never push, force-push, merge or delete branches; stop and ask at design approvals.

Hooks block pushes, history rewrites and `rm -rf`, and send you back to work when `.workflow/run_tests.py` fails. When a hook blocks you, tell the user. Do not look for another way.

## Workflows

The custom agents `mapper`, `implementer`, `tester` and `reviewer` are in `.codex/agents/`. Give each one only the task, the files and the test command. `mapper` and `reviewer` must not edit files.

1. **New feature or test suite:** brainstorming → writing-plans → `implementer` per task (test-driven-development + ponytail; wizard for bench steps) → `reviewer` → verification-before-completion.
2. **Existing repo, add a feature:** `mapper` (map + blast-radius) → `.workflow/run_tests.py` for a green baseline → brainstorming → writing-plans → `implementer` per task → full suite again: nothing that passed may fail → `reviewer`.
3. **Bug or failing test:** systematic-debugging (cause first; wizard for a bench repro) → failing repro test → ponytail fix → blast-radius on callers → `reviewer` → verification-before-completion.
4. **Tests for old code:** `mapper` (risky paths first) → writing-plans (one task per behaviour) → `tester` per task (test-driven-development, principle-prove-it-works, wizard) → technical-writing + unslop for the test spec → `reviewer`.
5. **Refactor or cleanup:** green baseline → `mapper` (blast-radius) → writing-plans (small steps, green after each) → `implementer` per step with ponytail → `reviewer` → verification-before-completion.
6. **Test spec, plan, report or README:** brainstorming (reader and need) → technical-writing → unslop → check every claim against the code and logs.
7. **Reviewing a colleague's change:** blast-radius → ponytail-review → principle-prove-it-works.

Save plans in `docs/plans/` and designs in `docs/designs/`, whatever path a skill names.

## Project facts

Fill these in. Codex reads this file in every session, so keep it short.

- Run the tests: `.workflow/run_tests.py` (set your command in that file)
- Run one test:
- Build:
- Test scripts live in:
