<#
.SYNOPSIS
Install or update ptts, Gradium's Phonon text-to-speech command line, on Windows x64.

.DESCRIPTION
Fetches the newest gradium-ai/xn-ptts release for Windows x64, checks the zip against the
release's SHA256SUMS file, and copies ptts.exe to -Exe. Each release pins the model revision
it was tested with, so updating the exe also updates the default model. Model weights and
voices download to the Hugging Face cache on first use, not next to the exe.

-Exe defaults to the PTTS environment variable when it is set, otherwise
%LOCALAPPDATA%\Programs\ptts\ptts.exe, which tts.py finds without any setup.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File install-ptts.ps1          # install or update
powershell -ExecutionPolicy Bypass -File install-ptts.ps1 -Check   # report only
#>
param(
    [string]$Exe = $(if ($env:PTTS) { $env:PTTS } else { Join-Path $env:LOCALAPPDATA 'Programs\ptts\ptts.exe' }),
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # the progress bar makes Invoke-WebRequest very slow

$repo = 'gradium-ai/xn-ptts'
$headers = @{ 'User-Agent' = 'ptts-install' }
$release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers $headers
$latest = $release.tag_name.TrimStart('v')
$installed = if (Test-Path $Exe) { ((& $Exe --version) -split '\s+')[-1] } else { $null }
Write-Host "Installed: $(if ($installed) { $installed } else { 'none' })  Latest: $latest  ($Exe)"
if ($installed -eq $latest) { Write-Host 'Up to date.'; return }
if ($Check) { return }

$zipName = "ptts-$latest-x86_64-pc-windows-msvc.zip"
$zipAsset = $release.assets | Where-Object name -eq $zipName
$sumsAsset = $release.assets | Where-Object name -eq 'SHA256SUMS'
if (-not $zipAsset -or -not $sumsAsset) { throw "Release v$latest has no $zipName or SHA256SUMS" }

# A new folder for every run: nothing left in it by an earlier run or another user can be installed.
$tmp = Join-Path ([IO.Path]::GetTempPath()) "ptts-install-$([guid]::NewGuid())"
New-Item -ItemType Directory $tmp | Out-Null
try {
    $zip = Join-Path $tmp $zipName
    $sums = Join-Path $tmp 'SHA256SUMS'
    Invoke-WebRequest $zipAsset.browser_download_url -OutFile $zip -UseBasicParsing -Headers $headers
    Invoke-WebRequest $sumsAsset.browser_download_url -OutFile $sums -UseBasicParsing -Headers $headers
    $line = Get-Content $sums | Where-Object { ($_ -split '\s+')[-1] -eq $zipName } | Select-Object -First 1
    if (-not $line) { throw "SHA256SUMS has no line for $zipName" }
    $expected = ($line -split '\s+')[0].ToLower()
    $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $expected) { throw "SHA-256 mismatch for ${zipName}: expected $expected, got $actual" }

    # Extract only the verified zip, into its own folder, and take ptts.exe from there.
    $unzipped = Join-Path $tmp 'unzipped'
    Expand-Archive $zip -DestinationPath $unzipped
    $new = @(Get-ChildItem $unzipped -Recurse -Filter 'ptts.exe')
    if ($new.Count -ne 1) { throw "$zipName has $($new.Count) ptts.exe files, expected 1" }
    $new = $new[0]
    $dir = Split-Path -Parent $Exe
    New-Item -ItemType Directory -Force $dir | Out-Null
    Copy-Item $new.FullName $Exe -Force
    Get-ChildItem $new.DirectoryName -Filter 'LICENSE*' | Copy-Item -Destination $dir -Force
    Write-Host "Installed ptts $latest to $Exe (sha256 of zip $actual)"
}
finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
