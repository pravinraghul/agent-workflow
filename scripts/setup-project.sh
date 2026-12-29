#!/usr/bin/env bash
# Optional: add the project files that a plugin cannot carry, and turn on the git hooks.
#
#   scripts/setup-project.sh [--codex] <project folder>
#
# Copies PROGRESS.md, HANDOFF.md, docs/plans/, .githooks/ and a run_tests.sh placeholder, and either
#   Claude Code (default): CLAUDE.md and .claude/settings.json (deny and ask rules), or
#   Codex (--codex): AGENTS.md, .codex/agents/ (the four agents) and .codex/hooks.json with its scripts.
# Run it twice, with and without --codex, for both. Files that the project already has are kept, never overwritten.
# On Windows, run scripts/setup-project.ps1 in PowerShell instead (or this one in Git Bash).
set -euo pipefail

codex=
case "${1:-}" in
  --codex) codex=1; shift ;;
esac
case "${1:-}" in
  ""|-h|--help) sed -n '2,10p' "$0"; exit 0 ;;
esac

repo=$(cd "$(dirname "$0")/.." && pwd)
src=$repo/templates
target=$(cd "$1" && pwd)
top=$(git -C "$target" rev-parse --show-toplevel 2>/dev/null) && top=$(cd "$top" && pwd) || top=
prefix=
[ -z "$top" ] || [ "$target" = "$top" ] || prefix="${target#"$top"/}/"

kept=()
place() {  # place <file under templates/, or an absolute path> <path in the project>
  local from="$1" to="$target/$2"
  [ "${from#/}" != "$from" ] || from="$src/$1"
  if [ ! -e "$to" ]; then
    mkdir -p "$(dirname "$to")"
    cp -p "$from" "$to"
  elif ! cmp -s "$from" "$to"; then
    kept+=("$2")
  fi
}

place PROGRESS.md PROGRESS.md
place HANDOFF.md HANDOFF.md
place docs/plans/README.md docs/plans/README.md
place githooks/pre-commit .githooks/pre-commit
place githooks/pre-push .githooks/pre-push
if [ -z "$codex" ]; then
  place CLAUDE.md CLAUDE.md
  place settings.json .claude/settings.json
else
  place AGENTS.md AGENTS.md
  for agent in "$src"/codex/agents/*.toml; do
    place "$agent" ".codex/agents/${agent##*/}"
  done
  for script in python.sh block_destructive.py require_tests.py rules-reminder.md; do
    place "$repo/hooks/$script" ".codex/hooks/$script"
  done
  # The plugin's Codex hooks, pointed at the copied scripts. Codex runs them from the session's folder,
  # so the path starts at the git root; outside git it is this folder's absolute path.
  base='$(git rev-parse --show-toplevel)/'"$prefix"
  [ -n "$top" ] || base="$target/"
  # Codex on Windows runs commandWindows in cmd.exe instead, so it gets this folder's Windows path, which
  # only Git Bash knows (pwd -W). Elsewhere the commandWindows lines are dropped; setup-project.ps1 writes them.
  win=$(cd "$target" && pwd -W 2>/dev/null) || win=
  if [ -n "$win" ]; then windows="s|%PLUGIN_ROOT%/hooks/|$win/.codex/hooks/|g"; else windows='/"commandWindows":/d'; fi
  hooks_json=$(mktemp)
  sed -e "s|\${PLUGIN_ROOT}/hooks/|$base.codex/hooks/|g" -e "$windows" "$repo/hooks/codex-hooks.json" > "$hooks_json"
  place "$hooks_json" .codex/hooks.json
  rm -f "$hooks_json"
fi
if [ ! -e "$target/run_tests.sh" ]; then
  cat > "$target/run_tests.sh" <<'EOF'
#!/bin/sh
# The one test command for this project. The Stop hook and the git pre-commit hook run this file.
# Replace the two lines below with your own, for example: make test, ctest --test-dir build, robot tests/
echo "No test command yet: edit run_tests.sh" >&2
exit 1
EOF
  chmod +x "$target/run_tests.sh"
fi
chmod +x "$target"/.githooks/*

echo "Added the project files to $target."
if [ ${#kept[@]} -gt 0 ]; then
  echo "Kept your own versions of these files. Merge them by hand if you want the new version:"
  printf '  %s\n' "${kept[@]}"
fi

[ -z "$codex" ] || echo "In Codex, run /hooks (or open Settings > Hooks in the app) to review and trust .codex/hooks.json."

if [ -z "$top" ]; then
  echo "$target is not a git repository. Run 'git init', then run this script again."
  exit 0
fi
hooks="${prefix}.githooks"
current=$(git -C "$top" config --get core.hooksPath || true)
if [ -n "$current" ] && [ "$current" != "$hooks" ]; then
  echo "Git hooks are NOT on: core.hooksPath is already '$current'. Call $hooks/pre-commit and $hooks/pre-push from your hooks, or run: git config core.hooksPath $hooks"
  exit 0
fi
if ls "$top"/.git/hooks 2>/dev/null | grep -qv '\.sample$'; then
  echo "Note: hooks in .git/hooks stop running once core.hooksPath is set. Move them to $hooks if you still need them."
fi
git -C "$top" config core.hooksPath "$hooks"
echo "Git hooks are on: pre-commit runs ./run_tests.sh, pre-push refuses pushes (ALLOW_PUSH=1 git push to push)."
