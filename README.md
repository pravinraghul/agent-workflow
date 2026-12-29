# agent-workflow

A curated skills workflow for Claude Code and Codex: 12 skills from Superpowers, Ponytail, P-stack and Matt Pocock, a `workflow` skill that picks the right chain, four subagents, seven workflows, and hooks that block pushes, history rewrites and `rm -rf` and keep the agent working until the tests pass. You don't need the full packs.

This is a plain repository, not a plugin. You clone it and run one Python script, `setup_project.py`, which copies everything into your project. It works the same on Windows, Linux and macOS.

The `workflow` skill and the `CLAUDE.md` and `AGENTS.md` files are soft rules: the agent reads them and usually follows them. The hooks, the deny rules and the git hooks are hard blocks: they refuse the action whatever the agent decides.

## Set up a project

You need Git and Python 3.9 or later. On Windows, install [Git for Windows](https://git-scm.com/download/win), because the hooks run with its sh.

```
git clone https://github.com/pravinraghul/agent-workflow.git
python agent-workflow/setup_project.py /path/to/your/project
```

It sets up Claude Code and Codex. Add `--claude` or `--codex` before the folder to set up only one. Run it again at any time: it adds what is missing and never overwrites a file the project already has. A file it kept is listed so you can merge it by hand.

| For | It adds |
| --- | --- |
| Claude Code | `CLAUDE.md`; the skills in `.claude/skills/`; the four agents in `.claude/agents/`; the hook scripts in `.claude/hooks/`; `.claude/settings.json` with the deny and ask rules and the three hooks |
| Codex | `AGENTS.md`; the skills in `.agents/skills/`, where Codex reads a project's skills; the four agents in `.codex/agents/`; the hook scripts in `.codex/hooks/`; `.codex/hooks.json` |
| Both | `.sessions/handoff.md`, `.workflow/run_tests.py`, `docs/plans/` and the git hooks in `.githooks/`, which it turns on with `core.hooksPath` |
| code-review-graph, when installed | its MCP server for each tool, and the graph in `.code-review-graph/`; see [Code review graph](#code-review-graph) |

It adds `.sessions/` and `.workflow/` to the project's `.gitignore`, appending to the file you have. Those two folders are your own notes and setup. Everything else, `.claude/`, `.codex/`, `.agents/`, `CLAUDE.md` and `AGENTS.md`, is meant to be committed so the whole team gets the same setup.

Then:

1. Set `TEST_COMMAND` in `.workflow/run_tests.py`, for example `"make test"`, `"python -m pytest"` or `"robot tests/"`. Until you do, it fails on purpose, so the agent and the pre-commit hook ask you for it.
2. In Codex, trust the hooks once: run `/hooks` in the CLI, or open **Settings > Hooks** in the desktop app. Codex skips new or changed hooks until you do.
3. Fill in the project facts at the end of `CLAUDE.md` and `AGENTS.md`.

To update a project to a newer version of this repository, `git pull` here and run the script again; delete a copied file first if you want its new version.

## Code review graph

[code-review-graph](https://github.com/tirth8205/code-review-graph) builds a local map of the code: functions, classes, who calls what, and which tests cover them. Its MCP server lets the agent find code and the blast radius of a change without reading every file. It is optional. To use it, install it before you run the setup script:

```
pip install code-review-graph
```

When it is installed, `setup_project.py` also:

- registers its MCP server for Claude Code in `.mcp.json`, and for Codex in `~/.codex/config.toml`, Codex's own settings file in your home folder
- builds the graph in `.code-review-graph/`, once, and adds that folder to `.gitignore`, because the graph holds paths on your machine and anyone can build it again
- turns on the git `post-commit` hook, which updates the graph with the files each commit changed

The graph is updated after each commit only, so files changed since the last commit may differ from it. Restart Claude Code or Codex after setup to load the server. Its own agent hooks, generated skills and `CLAUDE.md` text are left out; the templates already tell the agent to use the graph. When it is not installed, the script says so and skips this part. If you install it later, run the script again. `.mcp.json` holds full paths on your machine, so decide whether your team should commit it.

If you installed the earlier `agent-workflow` plugin, uninstall it (`/plugin` in Claude Code, `/plugins` in Codex), or the skills show twice and each hook runs twice.

## Notes for Codex

- The agents are TOML files. They set a reasoning effort (low for `mapper` and `tester`, medium for `implementer`, high for `reviewer`) and no model, so they use the session's model; add `model = "..."` to pin one.
- Codex agents inherit the session's sandbox and can't narrow it, so read-only for `mapper` and `reviewer` is an instruction only. The hooks still block pushes and `rm -rf` for them.
- Codex has no equivalent of the deny rules in `.claude/settings.json`; the hooks and the git hooks are the hard blocks.
- Codex runs hook commands from the session's folder, so start Codex in the project folder.

## Notes for Windows

- Claude Code runs hook commands in Git Bash. They start Python through `hooks/python.sh`, which tries `python3`, then `python`, then `py -3`, because on Windows `python3` is often only the Microsoft Store placeholder. The git pre-commit hook does the same.
- Codex runs hook commands with `cmd.exe` on Windows. On Windows, `setup_project.py` writes a `commandWindows` for each hook into `.codex/hooks.json`, with the project's full path; run it again if you move the folder.
- `.gitattributes` keeps Unix line endings in the sh scripts, and the setup script writes them with Unix line endings even from a Windows checkout.
- To push yourself in PowerShell: `$env:ALLOW_PUSH=1; git push; Remove-Item Env:ALLOW_PUSH`. In Git Bash: `ALLOW_PUSH=1 git push`.

## What's in this repository

| Part | Where | What it does |
| --- | --- | --- |
| 12 copied skills | `skills/` | the jobs in the table below |
| `workflow` skill | `skills/workflow/` | picks one of the seven workflows at the start of a task |
| 4 subagents | `agents/` (Claude Code), `templates/codex/agents/` (Codex) | `mapper`, `implementer`, `tester`, `reviewer` |
| 3 hooks | `hooks/` | block destructive commands, run the tests on Stop, repeat five rules on every prompt |
| Hook settings | `templates/settings.json`, `templates/codex/hooks.json` | wire the hooks into Claude Code and Codex |
| Project templates | `templates/` | `CLAUDE.md`, `AGENTS.md`, `handoff.md`, `run_tests.py`, `docs/plans/`, git hooks |
| Setup script | `setup_project.py` | copies all of the above into a project |

If you also use the full Superpowers, Ponytail or P-stack plugins, turn them off in projects that use this setup, because their startup instructions compete with this workflow.

## Which skill for which job

Superpowers is the base workflow. Ponytail keeps each change small and reviews it. P-stack shows what a change could break and proves it works. Matt Pocock's `wizard` turns manual bench steps into a script.

| Job | Skill | Pack | Why this one |
| --- | --- | --- | --- |
| Agree the design | `brainstorming` | Superpowers | agrees the design with you and waits for your approval |
| Break work into tasks | `writing-plans` | Superpowers | each task gets its files, its test and its commands |
| Write the failing test first | `test-driven-development` | Superpowers | refuses code before a test has failed |
| Find a bug's cause | `systematic-debugging` | Superpowers | cause before any fix |
| Check before calling it done | `verification-before-completion` | Superpowers | no claim without a command's output |
| Make the smallest change | `ponytail` | Ponytail | cuts extra layers and unrequested features |
| Review one change | `ponytail-review` | Ponytail | found a real bug in both benchmark tasks |
| See what a change could break | `blast-radius` | P-stack | finds callers beyond the diff and runs code to prove the key fact |
| Prove a test or result is real | `principle-prove-it-works` | P-stack | checks the real output, not a proxy |
| Structure a spec, plan or README | `technical-writing` | P-stack | reader first, one idea per section |
| Cut filler from documents | `unslop` | P-stack | removes vague and padded wording |
| Script manual bench steps | `wizard` | Matt Pocock | a step-by-step bash script for flashing a board or wiring a setup |

In the benchmark, Superpowers was fastest on the GPIO task, Ponytail's review caught a real bug in both tasks, and P-stack was slower but found and proved the key risk.

## Workflows

The `workflow` skill gives Claude these chains and the subagent for each step.

1. **New feature or test suite:** brainstorming → writing-plans → `implementer` per task (test-driven-development and ponytail; wizard for bench steps) → `reviewer` → verification-before-completion.
2. **Existing repo, add a feature:** `mapper` (map and blast-radius) → green baseline with `.workflow/run_tests.py` → brainstorming → writing-plans → `implementer` per task → full suite again: nothing that passed may fail → `reviewer`.
3. **Bug or failing test:** systematic-debugging (wizard for a bench repro) → failing repro test → ponytail fix → blast-radius on callers → `reviewer` → verification-before-completion.
4. **Tests for old code:** `mapper` (risky paths first) → writing-plans (one task per behaviour) → `tester` per task (test-driven-development, principle-prove-it-works, wizard) → technical-writing and unslop for the test spec → `reviewer`.
5. **Refactor or cleanup:** green baseline → `mapper` (blast-radius) → writing-plans (green after each step) → `implementer` per step with ponytail → `reviewer` → verification-before-completion.
6. **Test spec, plan, report or README:** brainstorming (reader and need) → technical-writing → unslop → check each claim against the code and logs.
7. **Reviewing a colleague's change:** blast-radius → ponytail-review → principle-prove-it-works.

## Subagents

| Agent | Model | Can edit | Job |
| --- | --- | --- | --- |
| `mapper` | Haiku | no | maps modules, build, tests and entry points; runs blast-radius |
| `implementer` | Sonnet (Haiku for copy-a-pattern tasks) | code and tests | one plan task, test first, smallest change |
| `tester` | Haiku | tests only (by instruction) | writes tests and proves each one fails when its behaviour breaks |
| `reviewer` | Sonnet (Opus for risky changes) | no | ponytail-review, principle-prove-it-works and verification-before-completion; returns pass or fail |

The main session holds the plan and the results: one fresh `implementer` per task, then `reviewer`, then the next task. The agents start without your conversation, so they judge the work and not the explanation. `mapper` and `reviewer` have no Edit or Write tool, so the reviewer can't quietly fix what it was asked to judge; they still have Bash to run tests, behind the same hooks. "Tests only" is a soft rule in the tester's instructions.

## What stops the agent

| Block | Where in the project | What it does |
| --- | --- | --- |
| `block_destructive.py` (PreToolUse) | `.claude/hooks/`, `.codex/hooks/` | exits with code 2 for `git push`, `git reset --hard`, `git clean -f`, force-deleting a branch, history rewrites and `rm -rf`, also in forms such as `git -C dir push`, `bash -c "git push"`, `xargs rm -r -f` or `Remove-Item -Recurse -Force` |
| `require_tests.py` (Stop) | `.claude/hooks/`, `.codex/hooks/` | runs `.workflow/run_tests.py` when the agent tries to finish with files changed since the tests last passed, and sends it back to work if they fail. It lets the second stop through, so it never loops, and does nothing in a project without `.workflow/run_tests.py`. |
| `rules-reminder.md` (UserPromptSubmit) | `.claude/hooks/`, `.codex/hooks/` | adds the five key rules to every prompt, so they survive long sessions |
| `permissions.deny` and `ask` | `.claude/settings.json` | refuses push, `reset --hard`, `clean`, `branch -D` and `rm -rf`; asks before commit, merge, rebase and switching to `main` |
| `pre-commit` | `.githooks/` | refuses a commit when `.workflow/run_tests.py` fails |
| `post-commit` | `.githooks/` | not a block: updates the code-review-graph graph after each commit, when the graph exists, and never fails the commit |
| `pre-push` | `.githooks/` | refuses every push, as a last guard. You push yourself with `ALLOW_PUSH=1 git push`; `--no-verify` also skips it, which is why the hook and deny rules refuse every `git push` from the agent. |

Limits:

- The PreToolUse hook splits the command into words and follows `bash -c` and `eval`, but a script that pushes or deletes by itself is not caught.
- The Stop hook runs the tests after any turn that changed files since they last passed, so keep `.workflow/run_tests.py` to the fast tests.
- Hooks enforce outcomes. They can't make the agent brainstorm or plan; your design approvals stay the real check.
- Protect `main` on the server too, so nothing reaches it without a reviewed pull request.

## Short sessions with state on disk

The chat is temporary; files hold the state.

- `.sessions/handoff.md`: a checklist of the plan's tasks at the top, ticked as each is done, and where the last session stopped at the bottom. `CLAUDE.md` and `AGENTS.md` tell the agent to read it first and update it after each plan task and before it stops. It is kept out of git.
- `docs/plans/`: plans from `writing-plans`, one numbered task list per file. The workflow skill moves the skill's own `docs/superpowers/` paths here.

Start each plan task in a fresh session (`/clear` in Claude Code); the handoff file carries the state.

## Copied skills

The skill folders are copied as they are in each source repository, and every pack is MIT licensed. The licence texts and the source commit of each pack are in `third-party-licenses/`.

- [Superpowers](https://github.com/obra/superpowers) 7.1.0 by Jesse Vincent: `brainstorming`, `writing-plans`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`
- [Ponytail](https://github.com/DietrichGebert/ponytail) 5.4.0 by DietrichGebert: `ponytail`, `ponytail-review`
- [pstack-claude](https://github.com/michael-denyer/pstack-claude) 1.0.2 by Michael Denyer: `blast-radius`, `principle-prove-it-works`, `technical-writing`, `unslop`. This is a Claude Code port of Lauren Tan's P-stack, whose original is in [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack). The port's text differs a little from the original: it drops the setting that lets a skill start only when you name it (on Claude Code that setting stops agents from loading the skill), adds one sentence to `blast-radius` and three short paragraphs to `principle-prove-it-works`. The port kept that setting for Codex in `principle-prove-it-works/agents/openai.yaml`, where it hides the skill from the model; this repository turns it on there, for the same reason.
- [Matt Pocock skills](https://github.com/mattpocock/skills) 1.3.2: `wizard`

The `workflow` skill is this repository's own. Left out on purpose: the rest of each pack. Superpowers' `subagent-driven-development` and `finishing-a-development-branch` are out too: the first runs its own implementer and reviewer prompts and does not stop between tasks, which clashes with the subagents and approval points here; and the second offers to push or merge, which the hooks block. GStack's `careful` is out because the hooks block the same commands for real, and `plan-eng-review` and `pr` to keep the set small.

## Tests

`python -m pytest tests` (needs pytest) checks both hooks with Claude Code and Codex sample input, the git hooks, `setup_project.py` for Claude Code, Codex and both (the copied skills match `skills/`, the copied hooks block a push and run the tests, `.gitignore` gets `.sessions/` and `.workflow/` once, existing files are kept, Unix line endings from a Windows checkout), the code-review-graph setup and post-commit hook with a stand-in for the tool, the Windows hook commands, the Codex agents against the Claude ones, and that the repository holds exactly the chosen skills and agents. The agent check needs Python 3.11 or later and is skipped on older versions.
