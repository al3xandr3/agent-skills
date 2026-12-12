<#
.SYNOPSIS
Link every skill in this repo into the local agent skill folders (Windows).

.DESCRIPTION
For each skills/<category>/<name>/SKILL.md, creates a directory junction
<dest>\<name> -> this repo's skill folder, in each destination that exists:
  ~\.claude\skills       Claude Code
  ~\.agents\skills       Codex, Copilot CLI and other Agent Skills harnesses
  ~\.omp\agent\skills    oh-my-pi (omp)
A `git pull` then updates every installed skill. Re-run after adding, removing
or renaming a skill. A real folder (not a link) with the same name is left
alone and reported, so local work is never deleted.
#>
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$dests = @('.claude\skills', '.agents\skills', '.omp\agent\skills') |
    ForEach-Object { Join-Path $HOME $_ } |
    Where-Object { Test-Path (Split-Path -Parent $_) }

$skills = Get-ChildItem (Join-Path $repo 'skills') -Recurse -Filter SKILL.md | ForEach-Object { $_.Directory }
foreach ($dest in $dests) {
    New-Item -ItemType Directory -Force $dest | Out-Null
    foreach ($skill in $skills) {
        $target = Join-Path $dest $skill.Name
        $item = Get-Item $target -Force -ErrorAction SilentlyContinue
        if ($item -and -not $item.LinkType) {
            Write-Warning "skipped $target (a real folder, not a link)"
            continue
        }
        if ($item) { $item.Delete() }
        New-Item -ItemType Junction -Path $target -Target $skill.FullName | Out-Null
        Write-Host "linked $target -> $($skill.FullName)"
    }
}
