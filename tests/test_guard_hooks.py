"""Tests for the plugin: its hooks, manifests, skills and agents, the git hooks and the setup script.

Run: python3 -m pytest tests
"""
import filecmp
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOKS = REPO / "hooks"


def run_hook(name, event, cwd=REPO, env=None):
    return subprocess.run([sys.executable, HOOKS / name], input=json.dumps(event), capture_output=True,
                          text=True, cwd=cwd, env={**os.environ, **(env or {})})


def bash(command, cwd):
    return run_hook("block_destructive.py", {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})


# --- PreToolUse: block_destructive.py -------------------------------------------------------------

BLOCKED = [
    "git push",
    "git push origin main",
    "git push --force",
    "git push -f origin feature",
    "git -C ../other push",
    'git -C "my dir" push',
    "git --git-dir /x/.git push",
    "git --work-tree=/x push",
    "sudo git push",
    "git branch -d --force old",
    "git branch -df old",
    "Remove-Item -Recurse -Force build",
    "git -c user.name=x push",
    "cd sub && git push",
    "ALLOW_PUSH=1 git push",
    "bash -c 'git push origin HEAD'",
    "git reset --hard",
    "git reset --hard HEAD~3",
    "git reset HEAD~1 --hard",
    "git clean -fd",
    "git clean -xfd",
    "git clean --force",
    "git branch -D old",
    "git branch --delete --force old",
    "git filter-branch --tree-filter x HEAD",
    "git filter-repo --path secret --invert-paths",
    "rm -rf build",
    "rm -fr build",
    "rm -r -f build",
    "rm -Rf /tmp/x",
    "rm --recursive --force build",
    "sudo rm -rf /",
    "find . -name '*.o' | xargs rm -rf",
    "make clean; rm -rf out",
]

ALLOWED = [
    "git status",
    "git commit -m 'add tests'",
    "git log --oneline",
    "git reset HEAD file.c",
    "git reset --soft HEAD~1",
    "git clean -n",
    "git branch -d merged-branch",
    "git stash",
    "rm build/old.o",
    "rm -r empty_dir",
    "rm -f stale.lock",
    "ls -rf",
    "grep -rf patterns.txt src",
    "python3 -m pytest -q",
    "echo pushing later",
    "git pushd",
    "git rm -rf src/old",
    'grep -rn "rm -rf" docs',
    "git commit -m 'note: never git push from here'",
    "git -C /x status",
    "Remove-Item build/old.o",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_destructive_command_is_blocked_with_exit_2(command):
    result = bash(command, REPO)
    assert result.returncode == 2, result.stderr
    assert result.stderr.strip()


@pytest.mark.parametrize("command", ALLOWED)
def test_safe_command_passes(command):
    result = bash(command, REPO)
    assert result.returncode == 0, result.stderr


def test_other_tools_are_ignored():
    event = {"tool_name": "Read", "tool_input": {"file_path": "git push"}}
    assert run_hook("block_destructive.py", event).returncode == 0


def test_bad_input_blocks_instead_of_passing():
    result = subprocess.run([sys.executable, HOOKS / "block_destructive.py"], input="not json",
                            capture_output=True, text=True)
    assert result.returncode == 2


# --- Stop: require_tests.py -----------------------------------------------------------------------

def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                   capture_output=True)


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    git(root, "init", "-q")
    (root / "a.txt").write_text("a")
    git(root, "add", ".")
    git(root, "commit", "-qm", "init")
    return root


def stop(root, active=False):
    event = {"hook_event_name": "Stop", "stop_hook_active": active, "cwd": str(root)}
    return run_hook("require_tests.py", event, cwd=root, env={"CLAUDE_PROJECT_DIR": str(root)})


def set_tests(root, exit_code):
    (root / "run_tests.sh").write_text(f"#!/bin/sh\necho test output here\nexit {exit_code}\n")
    git(root, "add", "run_tests.sh")
    git(root, "commit", "-qm", "tests")


def test_failing_tests_block_stop_when_files_changed(project):
    set_tests(project, 1)
    (project / "a.txt").write_text("changed")
    result = stop(project)
    assert result.returncode == 2
    assert "test output here" in result.stderr


def test_passing_tests_allow_stop(project):
    set_tests(project, 0)
    (project / "a.txt").write_text("changed")
    assert stop(project).returncode == 0


def test_no_changes_skips_the_tests(project):
    set_tests(project, 1)
    assert stop(project).returncode == 0


def test_untracked_file_counts_as_a_change(project):
    set_tests(project, 1)
    (project / "new.c").write_text("int x;")
    assert stop(project).returncode == 2


def test_second_stop_is_allowed_so_it_cannot_loop(project):
    set_tests(project, 1)
    (project / "a.txt").write_text("changed")
    assert stop(project, active=True).returncode == 0


def test_missing_test_script_allows_stop(project):
    (project / "a.txt").write_text("changed")
    assert stop(project).returncode == 0


# --- settings.json and the rules reminder ---------------------------------------------------------

def test_hooks_file_wires_three_hooks_to_existing_scripts():
    hooks = json.loads((REPO / "hooks/hooks.json").read_text())["hooks"]
    assert set(hooks) == {"PreToolUse", "Stop", "UserPromptSubmit"}
    for event in hooks.values():
        for group in event:
            for hook in group["hooks"]:
                for word in shlex.split(hook["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(REPO))):
                    if word.startswith(str(REPO)):
                        assert Path(word).exists(), word


def test_settings_template_denies_push():
    settings = json.loads((REPO / "templates/settings.json").read_text())
    assert "Bash(git push:*)" in settings["permissions"]["deny"]


def test_settings_template_has_the_plugin_hooks_pointed_at_the_project():
    settings = (REPO / "templates/settings.json").read_text()
    plugin = (REPO / "hooks/hooks.json").read_text()
    expected = plugin.replace("${CLAUDE_PLUGIN_ROOT}/hooks/", "${CLAUDE_PROJECT_DIR}/.claude/hooks/")
    assert json.loads(settings)["hooks"] == json.loads(expected)["hooks"]


def test_manifests_point_at_this_plugin():
    plugin = json.loads((REPO / ".claude-plugin/plugin.json").read_text())
    market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text())
    assert [(p["name"], p["source"]) for p in market["plugins"]] == [(plugin["name"], "./")]


def test_rules_reminder_is_short():
    lines = [l for l in (REPO / "hooks/rules-reminder.md").read_text().splitlines() if l.startswith("- ")]
    assert len(lines) == 5


def test_rules_stay_under_100_lines():
    for name in ("templates/CLAUDE.md", "templates/AGENTS.md", "skills/workflow/SKILL.md"):
        assert len((REPO / name).read_text().splitlines()) < 100, name


# --- git hooks ------------------------------------------------------------------------------------

def test_pre_push_refuses_unless_allowed(project):
    hook = REPO / "templates/githooks/pre-push"
    assert subprocess.run(["sh", hook], cwd=project, capture_output=True,
                          env={**os.environ, "ALLOW_PUSH": ""}).returncode == 1
    assert subprocess.run(["sh", hook], cwd=project, capture_output=True,
                          env={**os.environ, "ALLOW_PUSH": "1"}).returncode == 0


def test_pre_commit_runs_the_tests(project):
    shutil.copytree(REPO / "templates/githooks", project / ".githooks")
    hook = project / ".githooks/pre-commit"
    set_tests(project, 1)
    assert subprocess.run(["sh", hook], cwd=project, capture_output=True).returncode == 1
    set_tests(project, 0)
    assert subprocess.run(["sh", hook], cwd=project, capture_output=True).returncode == 0


# --- skills and install ---------------------------------------------------------------------------

PWSH = shutil.which("pwsh") or shutil.which("powershell")


def run_setup(shell, *args):
    if shell == "bash":
        command = ["bash", REPO / "scripts/setup-project.sh"]
    else:  # the PowerShell script, with its own spelling of the option
        command = [PWSH, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", REPO / "scripts/setup-project.ps1"]
        args = [{"--codex": "-Codex", "--claude": "-Claude"}.get(a, a) for a in args]
    return subprocess.run([*command, *map(str, args)], capture_output=True, text=True)


@pytest.fixture(params=["bash", "pwsh"])
def setup(request):
    """Runs scripts/setup-project.sh, then the same test again with scripts/setup-project.ps1."""
    if request.param == "pwsh" and not PWSH:
        pytest.skip("PowerShell (pwsh) is not installed")
    return lambda *args: run_setup(request.param, *args)


def hooks_path(root):
    return subprocess.run(["git", "config", "core.hooksPath"], cwd=root, capture_output=True, text=True).stdout.strip()


def skill_files(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def assert_skills_copied(folder):
    assert skill_files(folder) == skill_files(REPO / "skills"), folder
    for name in skill_files(folder):  # byte for byte, apart from line endings
        assert (folder / name).read_bytes().replace(b"\r\n", b"\n") == \
            (REPO / "skills" / name).read_bytes().replace(b"\r\n", b"\n"), name


def test_setup_adds_project_files_and_keeps_existing_ones(project, setup):
    (project / "CLAUDE.md").write_text("mine")
    result = setup("--claude", project)
    assert result.returncode == 0, result.stderr
    assert (project / "CLAUDE.md").read_text() == "mine" and "CLAUDE.md" in result.stdout
    for path in (".claude/settings.json", ".githooks/pre-push", ".githooks/pre-commit", "PROGRESS.md",
                 "HANDOFF.md", "docs/plans/README.md", "run_tests.sh"):
        assert (project / path).exists(), path
    assert hooks_path(project) == ".githooks"
    assert subprocess.run(["sh", "run_tests.sh"], cwd=project, capture_output=True).returncode == 1
    assert not (project / "AGENTS.md").exists() and not (project / ".codex").exists()
    assert not (project / ".agents").exists()


def test_setup_copies_skills_agents_and_working_hooks_for_claude_code(project, setup):
    result = setup("--claude", project)
    assert result.returncode == 0, result.stderr
    assert_skills_copied(project / ".claude/skills")
    assert {p.stem for p in (project / ".claude/agents").glob("*.md")} == AGENTS
    for agent in (project / ".claude/agents").glob("*.md"):
        line = re.search(r"^skills: (.*)$", agent.read_text(), re.M).group(1)
        assert all(name in EXPECTED_SKILLS for name in line.split(", ")), (agent.name, line)
    hooks = json.loads((project / ".claude/settings.json").read_text())["hooks"]
    assert "PLUGIN_ROOT" not in json.dumps(hooks)
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    pre = hooks["PreToolUse"][0]["hooks"][0]["command"]
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}})
    assert subprocess.run(["sh", "-c", pre], input=event, text=True, capture_output=True, cwd=project,
                          env=env).returncode == 2
    remind = hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
    out = subprocess.run(["sh", "-c", remind], text=True, capture_output=True, cwd=project, env=env).stdout
    assert out == (REPO / "hooks/rules-reminder.md").read_text()
    assert "Kept" not in setup("--claude", project).stdout


def test_setup_by_default_sets_up_claude_code_and_codex(project, setup):
    result = setup(project)
    assert result.returncode == 0, result.stderr
    for path in ("CLAUDE.md", "AGENTS.md", ".claude/settings.json", ".claude/hooks/require_tests.py",
                 ".codex/hooks.json", ".codex/hooks/require_tests.py"):
        assert (project / path).exists(), path
    assert_skills_copied(project / ".claude/skills")
    assert_skills_copied(project / ".agents/skills")
    assert {p.stem for p in (project / ".claude/agents").glob("*.md")} == AGENTS
    assert {p.stem for p in (project / ".codex/agents").glob("*.toml")} == AGENTS
    assert "turn it off" in result.stdout and "/hooks" in result.stdout


def test_second_setup_lists_no_kept_files(project, setup):
    setup(project)
    result = setup(project)
    assert result.returncode == 0 and "Kept" not in result.stdout


def test_setup_keeps_an_existing_hooks_path(project, setup):
    subprocess.run(["git", "config", "core.hooksPath", ".husky"], cwd=project, check=True)
    result = setup(project)
    assert hooks_path(project) == ".husky"
    assert "NOT on" in result.stdout


def test_setup_in_a_subfolder_points_git_at_its_hooks(project, setup):
    sub = project / "fw"
    sub.mkdir()
    setup(sub)
    assert hooks_path(project) == "fw/.githooks"
    (sub / "run_tests.sh").write_text("exit 0\n")
    assert subprocess.run(["sh", project / "fw/.githooks/pre-commit"], cwd=project).returncode == 0


EXPECTED_SKILLS = {"brainstorming", "writing-plans", "test-driven-development", "systematic-debugging",
                   "verification-before-completion", "ponytail", "ponytail-review",
                   "blast-radius", "principle-prove-it-works", "technical-writing", "unslop", "wizard"}


def test_plugin_holds_exactly_the_chosen_skills_and_agents():
    assert {p.name for p in (REPO / "skills").iterdir()} == EXPECTED_SKILLS | {"workflow"}
    assert {p.stem for p in (REPO / "agents").glob("*.md")} == {"mapper", "implementer", "tester", "reviewer"}


def test_workflow_table_and_agent_skills_name_real_skills():
    import re
    text = (REPO / "skills/workflow/SKILL.md").read_text()
    assert set(re.findall(r"^\| [^|]+ \| `([\w-]+)`", text, re.M)) == EXPECTED_SKILLS
    for agent in (REPO / "agents").glob("*.md"):
        line = re.search(r"^skills: (.*)$", agent.read_text(), re.M).group(1)
        for name in line.split(", "):
            plugin, skill = name.split(":")
            assert plugin == "agent-workflow" and skill in EXPECTED_SKILLS, (agent.name, name)


def test_stop_skips_the_tests_when_nothing_changed_since_they_passed(project):
    set_tests(project, 0)
    (project / "a.txt").write_text("changed")
    assert stop(project).returncode == 0
    set_tests(project, 1)  # committed, so the uncommitted changes are the same as when the tests passed
    assert stop(project).returncode == 0
    (project / "a.txt").write_text("changed again")
    assert stop(project).returncode == 2


# --- Codex ----------------------------------------------------------------------------------------

import re

AGENTS = {"mapper", "implementer", "tester", "reviewer"}


def codex_bash(command):
    """A PreToolUse event as Codex sends it."""
    event = {"session_id": "s", "turn_id": "t", "hook_event_name": "PreToolUse", "model": "m",
             "permission_mode": "default", "cwd": str(REPO), "tool_name": "Bash", "tool_use_id": "u",
             "tool_input": {"command": command}}
    return run_hook("block_destructive.py", event)


@pytest.mark.parametrize("command", ["git push", "rm -rf build", ["bash", "-lc", "git push origin main"],
                                     ["git", "reset", "--hard"]])
def test_codex_destructive_command_is_blocked(command):
    result = codex_bash(command)
    assert result.returncode == 2 and result.stderr.strip()


@pytest.mark.parametrize("command", ["git status", ["git", "commit", "-m", "never git push here"]])
def test_codex_safe_command_passes(command):
    assert codex_bash(command).returncode == 0


def test_codex_stop_uses_cwd_without_claude_project_dir(project):
    set_tests(project, 1)
    (project / "a.txt").write_text("changed")
    event = {"session_id": "s", "turn_id": "t", "hook_event_name": "Stop", "stop_hook_active": False,
             "last_assistant_message": "done", "cwd": str(project)}
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    result = subprocess.run([sys.executable, HOOKS / "require_tests.py"], input=json.dumps(event),
                            capture_output=True, text=True, cwd=project, env=env)
    assert result.returncode == 2 and "test output here" in result.stderr
    event["stop_hook_active"] = True
    result = subprocess.run([sys.executable, HOOKS / "require_tests.py"], input=json.dumps(event),
                            capture_output=True, text=True, cwd=project, env=env)
    assert result.returncode == 0 and result.stdout == ""


def test_codex_hooks_match_the_claude_hooks_and_name_existing_scripts():
    claude = json.loads((REPO / "hooks/hooks.json").read_text())["hooks"]
    codex = json.loads((REPO / "hooks/codex-hooks.json").read_text())["hooks"]
    assert set(codex) == set(claude)
    assert codex["PreToolUse"][0]["matcher"] == "^Bash$"
    for event in codex.values():
        for group in event:
            for hook in group["hooks"]:
                assert "CLAUDE_PLUGIN_ROOT" not in hook["command"] and "onFailure" not in hook
                scripts = [w for w in shlex.split(hook["command"]) if w.startswith("${PLUGIN_ROOT}/")]
                assert scripts and all((REPO / w.split("/", 1)[1]).exists() for w in scripts)


def test_codex_manifests_point_at_this_plugin():
    claude = json.loads((REPO / ".claude-plugin/plugin.json").read_text())
    codex = json.loads((REPO / "plugin.json").read_text())
    assert (codex["name"], codex["version"]) == (claude["name"], claude["version"])
    assert (REPO / codex["extensions"]["com.openai"]["hooks"]).exists()
    market = json.loads((REPO / ".agents/plugins/marketplace.json").read_text())
    assert market["name"] == json.loads((REPO / ".claude-plugin/marketplace.json").read_text())["name"]
    [entry] = market["plugins"]
    assert entry["name"] == codex["name"] and entry["source"] == {"source": "local", "path": "./"}
    assert entry["policy"]["installation"] and entry["policy"]["authentication"] and entry["category"]


def test_codex_agents_match_the_claude_agents():
    tomllib = pytest.importorskip("tomllib")  # Python 3.11 or later
    files = sorted((REPO / "templates/codex/agents").glob("*.toml"))
    assert {f.stem for f in files} == AGENTS
    for f in files:
        agent = tomllib.loads(f.read_text())
        claude = (REPO / f"agents/{f.stem}.md").read_text()
        assert agent["name"] == f.stem
        assert f"description: {agent['description']}" in claude
        assert agent["model_reasoning_effort"] in ("low", "medium", "high")
        skills = re.search(r"^skills: (.*)$", claude, re.M).group(1).replace("agent-workflow:", "").split(", ")
        assert all(f"`{skill}`" in agent["developer_instructions"] for skill in skills), f.name
        if f.stem in ("mapper", "reviewer"):
            assert "read-only" in agent["developer_instructions"]


def test_agents_md_has_five_rules_and_seven_workflows():
    text = (REPO / "templates/AGENTS.md").read_text()
    rules = text.split("## Rules for every session")[1].split("##")[0]
    assert len([l for l in rules.splitlines() if l.startswith("- ")]) == 5
    assert re.findall(r"^(\d)\. \*\*", text, re.M) == list("1234567")


def test_setup_codex_adds_agents_md_agents_and_working_hooks(project, setup):
    sub = project / "fw"
    sub.mkdir()
    result = setup("--codex", sub)
    assert result.returncode == 0, result.stderr
    assert "/hooks" in result.stdout
    assert not (sub / "CLAUDE.md").exists() and not (sub / ".claude").exists()
    assert {p.stem for p in (sub / ".codex/agents").glob("*.toml")} == AGENTS
    assert_skills_copied(sub / ".agents/skills")
    for path in ("AGENTS.md", ".codex/hooks/python.sh", ".codex/hooks/block_destructive.py", ".codex/hooks/require_tests.py",
                 ".codex/hooks/rules-reminder.md", ".githooks/pre-push", "run_tests.sh"):
        assert (sub / path).exists(), path
    hooks = json.loads((sub / ".codex/hooks.json").read_text())["hooks"]
    pre = hooks["PreToolUse"][0]["hooks"][0]["command"]
    assert "PLUGIN_ROOT" not in json.dumps(hooks)
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}})
    assert subprocess.run(["sh", "-c", pre], input=event, text=True, capture_output=True,
                          cwd=project).returncode == 2
    remind = hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
    out = subprocess.run(["sh", "-c", remind], text=True, capture_output=True, cwd=sub).stdout
    assert out == (REPO / "hooks/rules-reminder.md").read_text()
    assert "Kept" not in setup("--codex", sub).stdout


def test_codex_can_pick_every_skill_by_itself():
    # Codex leaves a skill out of the model's list when its agents/openai.yaml turns implicit use off,
    # and the workflow and agents expect to load every skill by name.
    for policy in (REPO / "skills").glob("*/agents/openai.yaml"):
        assert "allow_implicit_invocation: false" not in policy.read_text(), policy


# --- Windows ----------------------------------------------------------------------------------------

def test_python_launcher_passes_stdin_and_the_exit_code():
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}})
    result = subprocess.run(["sh", HOOKS / "python.sh", HOOKS / "block_destructive.py"], input=event,
                            capture_output=True, text=True)
    assert result.returncode == 2 and "push" in result.stderr


def test_python_launcher_skips_a_python3_that_does_not_run(tmp_path):
    # On Windows, python3 is often the Microsoft Store placeholder, which only prints a message.
    (tmp_path / "python3").write_text("#!/bin/sh\necho 'Python was not found' >&2\nexit 49\n")
    (tmp_path / "python3").chmod(0o755)
    (tmp_path / "python").symlink_to(sys.executable)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}})
    result = subprocess.run(["sh", HOOKS / "python.sh", HOOKS / "block_destructive.py"], input=event,
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0 and "not found" not in result.stderr


def test_codex_windows_commands_run_the_same_scripts():
    # Codex runs commandWindows with cmd.exe /C on Windows. Stand in for cmd and py -3 here.
    hooks = json.loads((REPO / "hooks/codex-hooks.json").read_text())["hooks"]
    commands = {event: groups[0]["hooks"][0]["commandWindows"] for event, groups in hooks.items()}
    for command in commands.values():
        assert command.startswith("py -3 ") and "%PLUGIN_ROOT%/hooks/" in command and "\\" not in command
    def run(event, stdin=""):
        line = commands[event].replace("%PLUGIN_ROOT%", str(REPO)).replace("py -3", shlex.quote(sys.executable), 1)
        return subprocess.run(["sh", "-c", line], input=stdin, capture_output=True, text=True)
    assert run("PreToolUse", json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}})).returncode == 2
    assert run("UserPromptSubmit").stdout == (REPO / "hooks/rules-reminder.md").read_text()


def test_stop_hook_finds_git_for_windows_sh(tmp_path, monkeypatch):
    sys.path.insert(0, str(HOOKS))
    try:
        import require_tests
    finally:
        sys.path.remove(str(HOOKS))
    sh = tmp_path / "Git/usr/bin/sh.exe"
    sh.parent.mkdir(parents=True)
    sh.write_text("")
    monkeypatch.setattr(require_tests, "os", type("os", (), {"name": "nt"}))  # Windows, for find_sh only
    monkeypatch.setattr(require_tests.shutil, "which", lambda name: None)
    monkeypatch.setattr(require_tests.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 0, stdout=f"{tmp_path}/Git/mingw64/libexec/git-core\n"))
    assert require_tests.find_sh() == str(sh)
    sh.unlink()
    assert require_tests.find_sh() is None


def test_setup_on_linux_drops_the_windows_commands(project):
    run_setup("bash", "--codex", project)
    assert "commandWindows" not in (project / ".codex/hooks.json").read_text()


@pytest.mark.skipif(not PWSH, reason="PowerShell (pwsh) is not installed")
def test_powershell_setup_writes_windows_commands_and_unix_line_endings(project, tmp_path):
    # A clone made on Windows with core.autocrlf has CRLF templates; sh needs LF in what is copied.
    repo = tmp_path / "agent-workflow"
    shutil.copytree(REPO, repo, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
    for name in ("templates/githooks/pre-commit", "templates/githooks/pre-push", "hooks/python.sh",
                 "skills/brainstorming/scripts/start-server.sh"):
        (repo / name).write_bytes((repo / name).read_bytes().replace(b"\n", b"\r\n"))
    result = subprocess.run([PWSH, "-NoProfile", "-File", repo / "scripts/setup-project.ps1", "--codex", project],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    for name in (".githooks/pre-commit", ".githooks/pre-push", ".codex/hooks/python.sh", "run_tests.sh",
                 ".agents/skills/brainstorming/scripts/start-server.sh"):
        assert b"\r" not in (project / name).read_bytes(), name
    hooks = json.loads((project / ".codex/hooks.json").read_bytes())["hooks"]  # also: no byte-order mark
    windows = hooks["PreToolUse"][0]["hooks"][0]["commandWindows"]
    assert windows == f'py -3 "{project.as_posix()}/.codex/hooks/block_destructive.py"'


@pytest.mark.skipif(not PWSH, reason="PowerShell (pwsh) is not installed")
def test_powershell_setup_prints_help_and_fails_on_a_missing_folder(tmp_path):
    script = ["-NoProfile", "-File", REPO / "scripts/setup-project.ps1"]
    assert "-Codex" in subprocess.run([PWSH, *script], capture_output=True, text=True).stdout
    assert subprocess.run([PWSH, *script, tmp_path / "missing"], capture_output=True, text=True).returncode != 0
