<#
.SYNOPSIS
Link every skill in this repo into the local agent skill folders (Windows).

.DESCRIPTION
For each skills/<category>/<name>/SKILL.md, creates a directory junction
<dest>\<name> -> this repo's skill folder, in each destination whose parent exists:
  ~\.claude\skills       Claude Code
  ~\.agents\skills       Codex, Copilot CLI and other Agent Skills harnesses
  ~\.omp\agent\skills    oh-my-pi (omp)
A `git pull` then updates every installed skill. Re-run after adding, removing
or renaming a skill: links into this repo whose skill is gone are removed.
A real folder, or a link that points somewhere else, with the same name is
left alone and reported, so other installs and local work are never touched.
#>
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$skillsRoot = Join-Path $repo 'skills'
$dests = @('.claude\skills', '.agents\skills', '.omp\agent\skills') |
    ForEach-Object { Join-Path $HOME $_ } |
    Where-Object { Test-Path -LiteralPath (Split-Path -Parent $_) }

# True when a link item points into this repo's skills folder.
function Test-OwnLink($item) {
    $target = @($item.Target)[0]
    return $target -and $target.StartsWith($skillsRoot + '\', [StringComparison]::OrdinalIgnoreCase)
}

$skills = Get-ChildItem -LiteralPath $skillsRoot -Recurse -Filter SKILL.md | ForEach-Object { $_.Directory }
foreach ($dest in $dests) {
    New-Item -ItemType Directory -Force -Path $dest | Out-Null

    # Remove links this script made for skills that no longer exist (the folder can
    # outlive its SKILL.md, for example when __pycache__ is left behind).
    foreach ($link in Get-ChildItem -LiteralPath $dest -Force | Where-Object { $_.LinkType }) {
        $linkTarget = @($link.Target)[0]
        if ((Test-OwnLink $link) -and -not (Test-Path -LiteralPath (Join-Path $linkTarget 'SKILL.md'))) {
            $link.Delete()
            Write-Host "removed $($link.FullName) (skill gone)"
        }
    }

    foreach ($skill in $skills) {
        $target = Join-Path $dest $skill.Name
        $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
        if ($item -and -not $item.LinkType) {
            Write-Warning "skipped $target (a real folder, not a link)"
            continue
        }
        if ($item -and -not (Test-OwnLink $item)) {
            Write-Warning "skipped $target (a link to $(@($item.Target)[0]), not this repo)"
            continue
        }
        if ($item) { $item.Delete() }
        # -Target expands wildcards, so escape [ and ] in folder names such as "Example [draft]".
        $source = [Management.Automation.WildcardPattern]::Escape($skill.FullName)
        New-Item -ItemType Junction -Path $target -Target $source | Out-Null
        Write-Host "linked $target -> $($skill.FullName)"
    }
}
