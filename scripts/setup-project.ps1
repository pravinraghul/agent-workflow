# Optional: add the project files that a plugin cannot carry, and turn on the git hooks.
# The Windows version of setup-project.sh, for PowerShell 5.1 (built into Windows) or PowerShell 7.
#
#   powershell -ExecutionPolicy Bypass -File scripts\setup-project.ps1 [-Codex] <project folder>
#
# Copies PROGRESS.md, HANDOFF.md, docs/plans/, .githooks/ and a run_tests.sh placeholder, and either
#   Claude Code (default): CLAUDE.md and .claude/settings.json (deny and ask rules), or
#   Codex (-Codex): AGENTS.md, .codex/agents/ (the four agents) and .codex/hooks.json with its scripts.
# Run it twice, with and without -Codex, for both. Files that the project already has are kept, never overwritten.
# The git hooks and run_tests.sh are sh scripts: Git for Windows runs them with its own sh.
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Path,
    [switch]$Codex,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'

# Accept the Bash script's spelling too: --codex, -h, --help.
$words = @($Path) + @($Rest) | Where-Object { $_ }
$Path = $null
$help = $false
foreach ($word in $words) {
    switch ($word) {
        '--codex' { $Codex = $true }
        { $_ -in '-h', '--help', '/?' } { $help = $true }
        default { if (-not $Path) { $Path = $word } }
    }
}
if ($help -or -not $Path) {
    Get-Content -LiteralPath $PSCommandPath -TotalCount 10
    exit 0
}

$onWindows = ($PSVersionTable.PSEdition -eq 'Desktop') -or $IsWindows
$repo = Split-Path -Parent $PSScriptRoot
$src = Join-Path $repo 'templates'
if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
    Write-Error "No such folder: $Path"
}
$target = (Resolve-Path -LiteralPath $Path).ProviderPath.TrimEnd('\', '/')
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Invoke-Git {
    # Runs git and returns its output, or $null when git fails or is missing. Hides git's stderr,
    # which Windows PowerShell 5.1 would otherwise turn into a stopping error.
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & git @args 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        return ($out -join "`n").Trim()
    } catch {
        return $null
    } finally {
        $ErrorActionPreference = $old
    }
}

function Get-FullPath([string]$p) {
    return [System.IO.Path]::GetFullPath($p).TrimEnd('\', '/')
}

$top = Invoke-Git -C $target rev-parse --show-toplevel
$prefix = ''
if ($top) {
    $top = Get-FullPath $top
    $same = if ($onWindows) { [string]::Equals($target, $top, 'OrdinalIgnoreCase') } else { $target -ceq $top }
    if (-not $same) {
        $prefix = $target.Substring($top.Length).TrimStart('\', '/').Replace('\', '/') + '/'
    }
}

$kept = New-Object System.Collections.Generic.List[string]

function Place([string]$From, [string]$To, [switch]$Lf) {
    # Place <file under templates/, or an absolute path> <path in the project>. -Lf writes Unix line endings,
    # which sh needs, even when Git checked the template out with Windows line endings.
    if (-not [System.IO.Path]::IsPathRooted($From)) { $From = Join-Path $src $From }
    $dest = Join-Path $target $To
    if ($Lf) {
        $bytes = $utf8.GetBytes([System.IO.File]::ReadAllText($From).Replace("`r`n", "`n"))
    } else {
        $bytes = [System.IO.File]::ReadAllBytes($From)
    }
    if (-not (Test-Path -LiteralPath $dest)) {
        $dir = Split-Path -Parent $dest
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
        [System.IO.File]::WriteAllBytes($dest, $bytes)
    } else {
        $have = [System.IO.File]::ReadAllBytes($dest)
        $same = ($have.Length -eq $bytes.Length)
        if ($same) {
            for ($i = 0; $i -lt $bytes.Length; $i++) {
                if ($have[$i] -ne $bytes[$i]) { $same = $false; break }
            }
        }
        if (-not $same) { $script:kept.Add($To) }
    }
}

Place 'PROGRESS.md' 'PROGRESS.md'
Place 'HANDOFF.md' 'HANDOFF.md'
Place 'docs/plans/README.md' 'docs/plans/README.md'
Place 'githooks/pre-commit' '.githooks/pre-commit' -Lf
Place 'githooks/pre-push' '.githooks/pre-push' -Lf
if (-not $Codex) {
    Place 'CLAUDE.md' 'CLAUDE.md'
    Place 'settings.json' '.claude/settings.json'
} else {
    Place 'AGENTS.md' 'AGENTS.md'
    foreach ($agent in Get-ChildItem -LiteralPath (Join-Path $src 'codex/agents') -Filter '*.toml' | Sort-Object Name) {
        Place $agent.FullName ".codex/agents/$($agent.Name)"
    }
    Place (Join-Path $repo 'hooks/python.sh') '.codex/hooks/python.sh' -Lf
    foreach ($script in 'block_destructive.py', 'require_tests.py', 'rules-reminder.md') {
        Place (Join-Path $repo "hooks/$script") ".codex/hooks/$script"
    }
    # The plugin's Codex hooks, pointed at the copied scripts. Codex runs them from the session's folder.
    # command (Linux, macOS, WSL) starts at the git root, as in setup-project.sh; commandWindows runs in
    # cmd.exe on Windows and gets this folder's absolute path, so run the script again if the folder moves.
    $slashed = $target.Replace('\', '/')
    $base = if ($top) { '$(git rev-parse --show-toplevel)/' + $prefix } else { "$slashed/" }
    $json = [System.IO.File]::ReadAllText((Join-Path $repo 'hooks/codex-hooks.json'))
    $json = $json.Replace('${PLUGIN_ROOT}/hooks/', "$base.codex/hooks/").Replace('%PLUGIN_ROOT%/hooks/', "$slashed/.codex/hooks/")
    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllBytes($tmp, $utf8.GetBytes($json.Replace("`r`n", "`n")))
        Place $tmp '.codex/hooks.json'
    } finally {
        Remove-Item -LiteralPath $tmp -Force
    }
}

$runTests = Join-Path $target 'run_tests.sh'
if (-not (Test-Path -LiteralPath $runTests)) {
    $placeholder = @(
        '#!/bin/sh'
        '# The one test command for this project. The Stop hook and the git pre-commit hook run this file.'
        '# Replace the two lines below with your own, for example: make test, ctest --test-dir build, robot tests/'
        'echo "No test command yet: edit run_tests.sh" >&2'
        'exit 1'
        ''
    ) -join "`n"
    [System.IO.File]::WriteAllBytes($runTests, $utf8.GetBytes($placeholder))
}
if (-not $onWindows -and (Get-Command chmod -ErrorAction SilentlyContinue)) {
    & chmod +x $runTests (Join-Path $target '.githooks/pre-commit') (Join-Path $target '.githooks/pre-push')
}

Write-Output "Added the project files to $target."
if ($kept.Count -gt 0) {
    Write-Output 'Kept your own versions of these files. Merge them by hand if you want the new version:'
    foreach ($file in $kept) { Write-Output "  $file" }
}

if ($Codex) { Write-Output 'In Codex, run /hooks (or open Settings > Hooks in the app) to review and trust .codex/hooks.json.' }

if (-not $top) {
    Write-Output "$target is not a git repository. Run 'git init', then run this script again."
    exit 0
}
$hooks = "${prefix}.githooks"
$current = Invoke-Git -C $top config --get core.hooksPath
if ($current -and $current -ne $hooks) {
    Write-Output "Git hooks are NOT on: core.hooksPath is already '$current'. Call $hooks/pre-commit and $hooks/pre-push from your hooks, or run: git config core.hooksPath $hooks"
    exit 0
}
$gitHooks = Join-Path $top '.git/hooks'
if ((Test-Path -LiteralPath $gitHooks -PathType Container) -and
    (Get-ChildItem -LiteralPath $gitHooks -File | Where-Object { $_.Name -notlike '*.sample' })) {
    Write-Output "Note: hooks in .git/hooks stop running once core.hooksPath is set. Move them to $hooks if you still need them."
}
if ($null -eq (Invoke-Git -C $top config core.hooksPath $hooks)) {
    Write-Error "Could not set core.hooksPath. Run: git config core.hooksPath $hooks"
}
Write-Output 'Git hooks are on: pre-commit runs ./run_tests.sh, pre-push refuses pushes (ALLOW_PUSH=1 git push in Git Bash to push).'
