"""Set up a project for agent-workflow, on Windows, Linux or macOS: copy everything into it, and turn on the git hooks.

    python setup_project.py [--claude | --codex] <project folder>

Both tools by default; --claude or --codex sets up only that one.
  Always:      .sessions/handoff.md, .workflow/run_tests.py, docs/plans/, .githooks/, and .sessions/ and
               .workflow/ added to the project's .gitignore
  Claude Code: CLAUDE.md, .claude/settings.json (deny and ask rules, hooks), .claude/skills/, .claude/agents/,
               .claude/hooks/
  Codex:       AGENTS.md, .agents/skills/, .codex/agents/, .codex/hooks.json, .codex/hooks/
  Graph:       when code-review-graph is installed, its MCP server for each tool, the graph built, and
               .code-review-graph/ added to .gitignore; the git post-commit hook keeps the graph up to date.
               Set CODE_REVIEW_GRAPH to its command to use another copy, or to nothing to skip it.
Files that the project already has are kept, never overwritten. Run it again to add what is missing.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TEMPLATES = REPO / "templates"
HOOK_SCRIPTS = ("python.sh", "block_destructive.py", "require_tests.py", "rules-reminder.md")
IGNORED = (".sessions/", ".workflow/")
GRAPH_DIR = ".code-review-graph/"
GRAPH_INSTALL = "pip install code-review-graph"
ON_WINDOWS = os.name == "nt"


def git(*args):
    """git's output, or None when git fails or is missing."""
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True)
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


class Project:
    def __init__(self, target):
        self.target = target
        self.kept = []

    def place_bytes(self, data, rel, executable=False):
        """Write data to <project>/rel unless the file is there; list it as kept when it differs."""
        dest = self.target / rel
        if dest.exists():
            if dest.read_bytes() != data:
                self.kept.append(rel)
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if executable and not ON_WINDOWS:
            dest.chmod(0o755)

    def place(self, source, rel):
        """Copy a file. sh scripts get Unix line endings, which sh needs, also from a Windows checkout."""
        data = Path(source).read_bytes()
        shell = rel.endswith(".sh") or rel.startswith(".githooks/")
        if shell:
            data = data.replace(b"\r\n", b"\n")
        self.place_bytes(data, rel, executable=shell or rel.endswith(".py"))

    def place_tree(self, source, rel):
        for path in sorted(Path(source).rglob("*")):
            if path.is_file():
                self.place(path, f"{rel}/{path.relative_to(source).as_posix()}")

    def place_hook_scripts(self, rel):
        for name in HOOK_SCRIPTS:
            self.place(REPO / "hooks" / name, f"{rel}/{name}")


def codex_hooks(target, top, prefix):
    """templates/codex/hooks.json pointed at the project's .codex/hooks/. Codex runs hook commands from the
    session's folder, so command starts at the git root (outside git, at this folder's absolute path).
    On Windows Codex runs commandWindows in cmd.exe, which gets this folder's absolute path; elsewhere it is dropped."""
    hooks = f"$(git rev-parse --show-toplevel)/{prefix}.codex/hooks" if top else f"{target.as_posix()}/.codex/hooks"
    config = json.loads((TEMPLATES / "codex/hooks.json").read_text(encoding="utf-8"))
    for groups in config["hooks"].values():
        for group in groups:
            for hook in group["hooks"]:
                hook["command"] = hook["command"].replace("{HOOKS}", hooks)
                if ON_WINDOWS:
                    hook["commandWindows"] = hook["commandWindows"].replace("{HOOKS_WINDOWS}", f"{target.as_posix()}/.codex/hooks")
                else:
                    hook.pop("commandWindows", None)
    return (json.dumps(config, indent=2) + "\n").encode()


def add_to_gitignore(target, entries=IGNORED):
    """Append entries to <project>/.gitignore, keeping what is there. Returns the lines added."""
    path = target / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    have = {line.strip().strip("/") for line in text.splitlines()}
    missing = [entry for entry in entries if entry.strip("/") not in have]
    if missing:
        if text and not text.endswith("\n"):
            text += "\n"
        path.write_text(text + "".join(f"{entry}\n" for entry in missing), encoding="utf-8")
    return missing


def graph_command():
    """The command that runs code-review-graph, or None when it is not installed."""
    chosen = os.environ.get("CODE_REVIEW_GRAPH")
    if chosen is not None:
        return [chosen] if chosen else None
    found = shutil.which("code-review-graph")
    if found:
        return [found]
    if importlib.util.find_spec("code_review_graph"):  # installed, but its script is not on PATH
        return [sys.executable, "-m", "code_review_graph"]
    return None


def set_up_graph(crg, top, platforms):
    """Register code-review-graph's MCP server for each tool and build the graph once. Its own agent hooks,
    skills and CLAUDE.md/AGENTS.md text are left out: the git post-commit hook does the updates."""
    def run(*args):
        try:
            result = subprocess.run([*crg, *args, "--repo", top], capture_output=True, text=True)
        except OSError as error:
            print(f"code-review-graph did not run: {error}")
            return False
        if result.returncode != 0:
            print(f"'code-review-graph {' '.join(args)}' failed:\n{(result.stderr or result.stdout).strip()}")
        return result.returncode == 0

    ok = all([run("install", "--platform", p, "--no-hooks", "--no-skills", "--no-instructions", "-y")
              for p in platforms])
    if not (Path(top) / GRAPH_DIR / "graph.db").exists():
        ok = run("build", "--quiet") and ok
    if ok:
        print(f"code-review-graph is set up for {' and '.join(platforms)}; the git post-commit hook updates "
              "the graph after each commit. Restart Claude Code or Codex to load its MCP server.")
    else:
        print("Run setup_project.py again once code-review-graph works.")


def turn_on_git_hooks(top, prefix):
    hooks = f"{prefix}.githooks"
    current = git("-C", top, "config", "--get", "core.hooksPath")
    if current and current != hooks:
        print(f"Git hooks are NOT on: core.hooksPath is already '{current}'. Call {hooks}/pre-commit, "
              f"{hooks}/pre-push and {hooks}/post-commit from your hooks, or run: git config core.hooksPath {hooks}")
        return
    git_hooks = Path(top) / ".git/hooks"
    if git_hooks.is_dir() and any(not p.name.endswith(".sample") for p in git_hooks.iterdir() if p.is_file()):
        print(f"Note: hooks in .git/hooks stop running once core.hooksPath is set. Move them to {hooks} if you still need them.")
    if git("-C", top, "config", "core.hooksPath", hooks) is None:
        sys.exit(f"Could not set core.hooksPath. Run: git config core.hooksPath {hooks}")
    print("Git hooks are on: pre-commit runs .workflow/run_tests.py, pre-push refuses pushes "
          "(ALLOW_PUSH=1 git push to push yourself).")


def main(argv):
    claude = codex = True
    if argv and argv[0] == "--claude":
        codex = False
        argv = argv[1:]
    elif argv and argv[0] == "--codex":
        claude = False
        argv = argv[1:]
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    target = Path(argv[0])
    if not target.is_dir():
        sys.exit(f"No such folder: {target}")
    target = target.resolve()

    top = git("-C", str(target), "rev-parse", "--show-toplevel")
    prefix = ""
    if top:
        top = str(Path(top).resolve())
        if Path(top) != target:
            prefix = target.relative_to(top).as_posix() + "/"

    project = Project(target)
    project.place(TEMPLATES / "sessions/handoff.md", ".sessions/handoff.md")
    project.place(TEMPLATES / "workflow/run_tests.py", ".workflow/run_tests.py")
    project.place(TEMPLATES / "docs/plans/README.md", "docs/plans/README.md")
    project.place(TEMPLATES / "githooks/pre-commit", ".githooks/pre-commit")
    project.place(TEMPLATES / "githooks/pre-push", ".githooks/pre-push")
    project.place(TEMPLATES / "githooks/post-commit", ".githooks/post-commit")
    if claude:
        project.place(TEMPLATES / "CLAUDE.md", "CLAUDE.md")
        project.place(TEMPLATES / "settings.json", ".claude/settings.json")  # its hooks run .claude/hooks/
        project.place_tree(REPO / "skills", ".claude/skills")
        for agent in sorted((REPO / "agents").glob("*.md")):
            project.place(agent, f".claude/agents/{agent.name}")
        project.place_hook_scripts(".claude/hooks")
    if codex:
        project.place(TEMPLATES / "AGENTS.md", "AGENTS.md")
        project.place_tree(REPO / "skills", ".agents/skills")  # Codex reads a project's skills from .agents/skills
        for agent in sorted((TEMPLATES / "codex/agents").glob("*.toml")):
            project.place(agent, f".codex/agents/{agent.name}")
        project.place_hook_scripts(".codex/hooks")
        project.place_bytes(codex_hooks(target, top, prefix), ".codex/hooks.json")
    crg = graph_command() if top else None
    added = add_to_gitignore(target, IGNORED + (GRAPH_DIR,) if crg else IGNORED)

    print(f"Set up {target} for {' and '.join(n for n, on in (('Claude Code', claude), ('Codex', codex)) if on)}.")
    if added:
        print(f"Added {', '.join(added)} to .gitignore.")
    if project.kept:
        print("Kept your own versions of these files. Merge them by hand if you want the new version:")
        for rel in project.kept:
            print(f"  {rel}")
    print("Next: set TEST_COMMAND in .workflow/run_tests.py.")
    if codex:
        print("In Codex, run /hooks (or open Settings > Hooks in the app) to review and trust .codex/hooks.json.")
    if not top:
        print(f"{target} is not a git repository. Run 'git init', then run this script again.")
        return 0
    turn_on_git_hooks(top, prefix)
    if crg:
        set_up_graph(crg, top, [n for n, on in (("claude", claude), ("codex", codex)) if on])
    else:
        print(f"code-review-graph is not installed, so the graph is skipped. To add it: {GRAPH_INSTALL}, "
              "then run this script again.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
