# agent-workflow

A Claude Code and Codex plugin, `agent-workflow`, that installs a curated skills workflow into any workspace: 12 skills from Superpowers, Ponytail, P-stack and Matt Pocock, four subagents, seven workflows, and hooks that block pushes, history rewrites and `rm -rf` and keep Claude working until the tests pass. You don't need the full packs.

The workflow skill and the `CLAUDE.md` template are soft rules: Claude reads them and usually follows them. The hooks, the deny rules and the git hooks are hard blocks: they refuse the action whatever Claude decides.

## Install

In Claude Code (2.1.275 or later), run:

```
/plugin install agent-workflow --marketplace pravinraghul/agent-workflow
```

Or in two steps, on any version with plugins:

```
/plugin marketplace add pravinraghul/agent-workflow
/plugin install agent-workflow@pravinraghul
```

The hooks need Python 3.9 or later. The plugin install adds the skills, agents and hooks to Claude Code, not to your project.

### Or copy everything into the project

To see and keep the whole setup in the project folder, for example to commit it for your team, run the setup script once in each project. It needs no plugin:

```
git clone https://github.com/pravinraghul/agent-workflow.git
agent-workflow/scripts/setup-project.sh /path/to/your/project
```

On Windows, run the PowerShell version instead (see [Windows](#windows)):

```
powershell -ExecutionPolicy Bypass -File agent-workflow\scripts\setup-project.ps1 C:\path\to\your\project
```

By default it sets up both Claude Code and Codex. Add `--claude` (`-Claude` in PowerShell) or `--codex` (`-Codex`) to set up only one.

| For | It adds |
| --- | --- |
| Both | `PROGRESS.md`, `HANDOFF.md`, `docs/plans/`, the git hooks in `.githooks/` and a `run_tests.sh` placeholder |
| Claude Code | `CLAUDE.md`; `.claude/skills/` (all 13 skills); `.claude/agents/` (the four agents); `.claude/hooks/` (the hook scripts); `.claude/settings.json` with the deny and ask rules and the three hooks, pointed at `.claude/hooks/` |
| Codex | `AGENTS.md`; `.agents/skills/` (all 13 skills, where Codex reads a project's skills); `.codex/agents/` (the four agents); `.codex/hooks/` (the hook scripts); `.codex/hooks.json` pointed at them |

It keeps any file the project already has and lists it so you can merge by hand. Put your test command in `run_tests.sh`, for example `make test` or `robot tests/`. Until you do, it fails on purpose, so Claude and the pre-commit hook ask for it. In Codex, trust the hooks once with `/hooks` (see [Codex](#codex)).

Use the plugin or the project copy, not both. With both, each skill and agent shows twice and each hook runs twice. After running the setup script, turn the plugin off for that project: in Claude Code, `/plugin` and disable `agent-workflow`; in Codex, `/plugins`. Or run the script only for the parts the plugin doesn't carry: the copied `.claude/settings.json` deny rules, `CLAUDE.md` or `AGENTS.md` and the git hooks are useful with the plugin too, so delete `.claude/skills/`, `.claude/agents/`, `.agents/skills/` and the `hooks` part of `.claude/settings.json` if you keep the plugin.

## Codex

The same repository is a Codex plugin. Codex reads the same `skills/` folder and hook scripts; only the manifests, the hooks file and the agent files are its own. The paths below are for Linux, macOS or WSL; on native Windows, see [Windows](#windows).

1. Add the marketplace: `codex plugin marketplace add pravinraghul/agent-workflow`.
2. Install `agent-workflow`: in the CLI, run `/plugins`; in the desktop app, open the **Plugins** tab. Start a new session afterwards.
3. Add the project files: `agent-workflow/scripts/setup-project.sh --codex /path/to/your/project`. It adds `AGENTS.md`, `PROGRESS.md`, `HANDOFF.md`, `docs/plans/`, the git hooks, `run_tests.sh`, the skills in `.agents/skills/`, the four agents in `.codex/agents/` and `.codex/hooks.json` with its scripts in `.codex/hooks/`. Leave out `--codex` to set up Claude Code too. Steps 1 and 2 are optional once the project has its own copy; see [Or copy everything into the project](#or-copy-everything-into-the-project).
4. Trust the hooks: Codex skips new or changed hooks until you review them with `/hooks` in the CLI, or **Settings > Hooks** in the desktop app.

Differences from Claude Code:

- Codex's docs say a plugin's own hooks (`hooks/codex-hooks.json`) run only for manual installs in the desktop app, so for the CLI the setup script also writes the project's `.codex/hooks.json`. Codex CLI 0.180.0 lists both sets after a CLI install; if both run, each check runs twice, which is harmless.
- The agents are TOML files, `templates/codex/agents/*.toml`. They set a reasoning effort (low for `mapper` and `tester`, medium for `implementer`, high for `reviewer`) and no model, so they use the session's model; add `model = "..."` to pin one. Copy them to `~/.codex/agents/` to use them in every project.
- Codex agents inherit the session's sandbox and can't narrow it, so read-only for `mapper` and `reviewer` is an instruction only. The hooks still block pushes and `rm -rf` for them.
- Codex has no equivalent of `.claude/settings.json` here; the hooks and the git hooks are the hard blocks.
- Codex runs hook commands from the session's folder and the Stop hook looks for `run_tests.sh` there, so start Codex in the project folder.

## Windows

Install [Git for Windows](https://git-scm.com/download/win) and Python 3.9 or later from [python.org](https://www.python.org/downloads/windows/) (or `winget install Python.Python.3.12`), which includes the `py` launcher. The git hooks and `run_tests.sh` are sh scripts; Git for Windows runs them with its own sh, so they work from PowerShell, cmd and Git Bash alike.

1. Either install the plugin in Claude Code or Codex as above, or copy everything into the project in step 2. Not both, or the skills show twice.
2. In PowerShell, set up the project. By default this copies the skills, agents and hooks for both Claude Code and Codex; add `-Claude` or `-Codex` for only one:

   ```
   git clone https://github.com/pravinraghul/agent-workflow.git
   powershell -ExecutionPolicy Bypass -File agent-workflow\scripts\setup-project.ps1 C:\path\to\your\project
   ```

   `setup-project.ps1` adds the same files as `setup-project.sh` and keeps any file the project already has. It writes the sh scripts with Unix line endings, which sh needs. `-ExecutionPolicy Bypass` applies to this one run, because Windows blocks downloaded scripts by default. In Git Bash, `setup-project.sh` works too.
3. Put your test command in `run_tests.sh`, for example `python -m pytest` or `robot tests/`.
4. To push yourself, run `ALLOW_PUSH=1 git push` in Git Bash. In PowerShell: `$env:ALLOW_PUSH=1; git push; Remove-Item Env:ALLOW_PUSH`.

How the hooks run on Windows:

- Claude Code runs hook commands in Git Bash. They start Python through `hooks/python.sh`, which tries `python3`, then `python`, then `py -3`, because on Windows `python3` is often only the Microsoft Store placeholder. Without Git Bash, Claude Code falls back to PowerShell and the hooks can't run, so install Git for Windows.
- Codex runs hook commands with `cmd.exe` on Windows, so `hooks/codex-hooks.json` gives each hook a `commandWindows` that uses `py -3`. `setup-project.ps1` writes these into the project's `.codex/hooks.json` with the project's full path; run it again if you move the folder. `setup-project.sh` writes them only when run in Git Bash.
- The Stop hook runs `run_tests.sh` with the `sh` on the PATH, or else the one that comes with Git for Windows.
- `.gitattributes` keeps Unix line endings in the sh scripts and hook scripts when Git checks them out on Windows.

## What's in the plugin

| Part | Where | What it does |
| --- | --- | --- |
| 12 copied skills | `skills/` | the jobs in the table below |
| `workflow` skill | `skills/workflow/` | picks one of the seven workflows at the start of a task |
| 4 subagents | `agents/` | `mapper`, `implementer`, `tester`, `reviewer` |
| 3 hooks | `hooks/` | block destructive commands, run the tests on Stop, repeat five rules on every prompt |
| Project templates | `templates/` | copied into a project, with the skills, agents and hooks, by `scripts/setup-project.sh`, or `scripts/setup-project.ps1` on Windows |
| Codex files | `plugin.json`, `.agents/plugins/marketplace.json`, `hooks/codex-hooks.json`, `templates/AGENTS.md`, `templates/codex/agents/` | the Codex manifest, marketplace, hooks, rules file and agents |

Claude Code shows them under the plugin's name, for example `/agent-workflow:brainstorming` and `agent-workflow:reviewer`. If you also use the full Superpowers, Ponytail or P-stack plugins, turn them off in projects that use this one, because their startup instructions compete with this workflow.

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
2. **Existing repo, add a feature:** `mapper` (map and blast-radius) → green baseline with `./run_tests.sh` → brainstorming → writing-plans → `implementer` per task → full suite again: nothing that passed may fail → `reviewer`.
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

| Block | Comes from | What it does |
| --- | --- | --- |
| `hooks/block_destructive.py` (PreToolUse) | plugin | exits with code 2 for `git push`, `git reset --hard`, `git clean -f`, force-deleting a branch, history rewrites and `rm -rf`, also in forms such as `git -C dir push`, `bash -c "git push"`, `xargs rm -r -f` or `Remove-Item -Recurse -Force` |
| `hooks/require_tests.py` (Stop) | plugin | runs `./run_tests.sh` when Claude tries to finish with files changed since the tests last passed, and sends it back to work if they fail. It lets the second stop through, so it never loops, and does nothing in a project without `run_tests.sh`. |
| `hooks/rules-reminder.md` (UserPromptSubmit) | plugin | adds the five key rules to every prompt, so they survive long sessions |
| `permissions.deny` and `ask` in `.claude/settings.json` | setup script | refuses push, `reset --hard`, `clean`, `branch -D` and `rm -rf`; asks before commit, merge, rebase and switching to `main`. The plugin manifest has no place for permission rules, so these come from the template. |
| `.githooks/pre-commit` | setup script | refuses a commit when `./run_tests.sh` fails |
| `.githooks/pre-push` | setup script | refuses every push, as a last guard. You push yourself with `ALLOW_PUSH=1 git push`; `--no-verify` also skips it, which is why the hook and deny rules refuse every `git push` from Claude. |

Limits:

- The plugin's hooks run in every project where the plugin is on.
- The PreToolUse hook splits the command into words and follows `bash -c` and `eval`, but a script that pushes or deletes by itself is not caught.
- The Stop hook runs the tests after any turn that changed files since they last passed, so keep `run_tests.sh` to the fast tests.
- Hooks enforce outcomes. They can't make Claude brainstorm or plan; your design approvals stay the real check.
- Protect `main` on the server too, so nothing reaches it without a reviewed pull request.

## Short sessions with state on disk

The chat is temporary; files hold the state.

- `docs/plans/`: plans from `writing-plans`, one numbered task list per file. The workflow skill moves the skill's own `docs/superpowers/` paths here.
- `PROGRESS.md`: one line per task with its status, commit and test result.
- `HANDOFF.md`: at most 20 lines on what was done, what is next and what to watch for.

Start each plan task in a fresh session with `/clear`. The `CLAUDE.md` template tells Claude to read `PROGRESS.md` and `HANDOFF.md` first.

## Copied skills

The skill folders are copied as they are in each source repository, and every pack is MIT licensed. The licence texts and the source commit of each pack are in `third-party-licenses/`.

- [Superpowers](https://github.com/obra/superpowers) 7.1.0 by Jesse Vincent: `brainstorming`, `writing-plans`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`
- [Ponytail](https://github.com/DietrichGebert/ponytail) 5.4.0 by DietrichGebert: `ponytail`, `ponytail-review`
- [pstack-claude](https://github.com/michael-denyer/pstack-claude) 1.0.2 by Michael Denyer: `blast-radius`, `principle-prove-it-works`, `technical-writing`, `unslop`. This is a Claude Code port of Lauren Tan's P-stack, whose original is in [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack). The port's text differs a little from the original: it drops the setting that lets a skill start only when you name it (on Claude Code that setting stops agents from loading the skill), adds one sentence to `blast-radius` and three short paragraphs to `principle-prove-it-works`. The port kept that setting for Codex in `principle-prove-it-works/agents/openai.yaml`, where it hides the skill from the model; this repository turns it on there, for the same reason.
- [Matt Pocock skills](https://github.com/mattpocock/skills) 1.3.2: `wizard`

The `workflow` skill is this repository's own. Left out on purpose: the rest of each pack. Superpowers' `subagent-driven-development` and `finishing-a-development-branch` are out too: the first runs its own implementer and reviewer prompts and does not stop between tasks, which clashes with the subagents and approval points here; and the second offers to push or merge, which the hooks block. GStack's `careful` is out because the hooks block the same commands for real, and `plan-eng-review` and `pr` to keep the set small.

## Tests

`python3 -m pytest tests` (needs pytest) checks both hooks with Claude Code and Codex sample input, the git hooks, both setup scripts for Claude Code, Codex and both (including that the copied skills match `skills/` and the copied hooks block a push) (the PowerShell one only when `pwsh` is installed), the Windows hook commands, both sets of manifests, the Codex agents against the Claude ones, and that the plugin holds exactly the chosen skills and agents. The agent check needs Python 3.11 or later and is skipped on older versions. `claude plugin validate .` checks the Claude Code plugin and marketplace files.
