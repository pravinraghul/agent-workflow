# CLAUDE.md

At the start of every session, read `.sessions/handoff.md` before doing anything. Update it after each plan task and before you stop: tick the checklist, then rewrite where you stopped.

This project uses the `agent-workflow` skills and agents in `.claude/`. Before any feature, bug fix, test, refactor, review or document, use the `workflow` skill to pick the workflow.

If the project has `.code-review-graph/`, use the code-review-graph MCP tools to find code, callers and the blast radius of a change before reading many files. The graph updates after each commit, so the source wins where they differ.

## Rules for every session

- Never write code before a failing test exists, except for docs-only work.
- Make the smallest change that passes. No extra abstractions or features nobody asked for.
- Before calling work done, run `.workflow/run_tests.py` and show the output.
- Stop and ask at design approval points. Do not skip the brainstorming check-ins.
- Do not push, force-push, merge or delete branches. Commit only when the user asks.
- Start a fresh session when the context gets long; `.sessions/handoff.md` carries the state.
- Hooks block pushes, history rewrites and `rm -rf`, and send you back to work when `.workflow/run_tests.py` fails. When a hook blocks you, tell the user. Do not look for another way.

## Project facts

Fill these in. Claude reads this file in every session, so keep it short.

- Run the tests: `.workflow/run_tests.py` (set your command in that file)
- Run one test:
- Build:
- Test scripts live in:
