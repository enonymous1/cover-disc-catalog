# copy-sidecars-pc-gamer.ps1 - copy catalog sidecars beside the disc archives.
#
# The repo exports in data\exports are canonical and guard-tested.
# This script copies them next to the per-disc .7z archives so the
# backup folder is self-describing without the repo or the website:
#   - each per-disc JSON sidecar lands beside its matching .7z file
#   - manifest.csv, manifest.json, and cover-discs.dat land in the
#     _review subfolder, with the other review files
#
# Copies are generated files. Never hand-edit a copy; update the
# catalog, regenerate the exports in the repo, then rerun this
# script. A copy whose hash already matches the repo source is
# skipped. A stale copy is overwritten. Nothing else is touched:
# archives are never overwritten, no file is deleted, and only the
# sidecar, manifest, and DAT filenames this script owns are written.
#
# Each copied file is hash-verified against its repo source
# (SHA-256) and the result is reported per file.
#
# Exit codes: 0 = every sidecar matched an archive and verified,
# 1 = setup error (repo exports or archive folder missing),
# 2 = finished with mismatches (sidecar with no matching archive,
# or a copied file whose hash differs from the repo source).
#
# Run (single line):
#   powershell -ExecutionPolicy Bypass -File 'F:\xfer\copy-sidecars-pc-gamer.ps1'
# If the repo or archives live somewhere else, add parameters, for
# example: -RepoPath 'D:\Code\cover-disc-catalog' -ArchiveDir 'D:\pc-gamer-per-disc'

param(
    [string]$RepoPath = 'F:\xfer\cover-disc-catalog',
    [string]$ArchiveDir = 'F:\xfer\pc-gamer-per-disc',
    [string]$ReviewDir = ''
)

$ErrorActionPreference = 'Continue'
if ($ReviewDir -eq '') { $ReviewDir = Join-Path $ArchiveDir '_review' }
$ExportsDir = Join-Path $RepoPath 'data\exports'

function Write-Step {
    param([string]$Message)
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "[$stamp] $Message"
}

if (-not (Test-Path -LiteralPath $ExportsDir)) {
    Write-Host "ERROR: repo exports not found at $ExportsDir"
    Write-Host 'Extract the cover-disc-catalog zip, then rerun with -RepoPath pointing at that folder.'
    exit 1
}
if (-not (Test-Path -LiteralPath $ArchiveDir)) {
    Write-Host "ERROR: archive folder not found: $ArchiveDir"
    Write-Host 'Run recompress-pc-gamer.ps1 first, or pass -ArchiveDir with the right path.'
    exit 1
}
if (-not (Test-Path -LiteralPath $ReviewDir)) {
    New-Item -ItemType Directory -Path $ReviewDir -Force | Out-Null
}

$sidecars = @(Get-ChildItem -LiteralPath $ExportsDir -File -Filter '*.json' |
    Where-Object { $_.Name -ne 'manifest.json' } | Sort-Object Name)
if ($sidecars.Count -eq 0) {
    Write-Host "ERROR: no per-disc sidecars found in $ExportsDir"
    exit 1
}
Write-Step "Sidecars in repo exports: $($sidecars.Count)"
Write-Step "Archive folder: $ArchiveDir"
Write-Step "Review folder: $ReviewDir"

$copied = 0
$skipped = 0
$mismatched = 0
$index = 0
foreach ($sidecar in $sidecars) {
    $index++
    $baseName = [System.IO.Path]::GetFileNameWithoutExtension($sidecar.Name)
    $archiveFile = Join-Path $ArchiveDir ($baseName + '.7z')
    if (-not (Test-Path -LiteralPath $archiveFile)) {
        Write-Host "[$index/$($sidecars.Count)] MISMATCH $($sidecar.Name): no matching archive $archiveFile"
        $mismatched++
        continue
    }
    $destFile = Join-Path $ArchiveDir $sidecar.Name
    $sourceHash = (Get-FileHash -LiteralPath $sidecar.FullName -Algorithm SHA256).Hash
    if ((Test-Path -LiteralPath $destFile) -and
        ((Get-FileHash -LiteralPath $destFile -Algorithm SHA256).Hash -eq $sourceHash)) {
        Write-Host "[$index/$($sidecars.Count)] $($sidecar.Name): copy already current, skipped."
        $skipped++
        continue
    }
    Copy-Item -LiteralPath $sidecar.FullName -Destination $destFile -Force
    $destHash = (Get-FileHash -LiteralPath $destFile -Algorithm SHA256).Hash
    if ($destHash -eq $sourceHash) {
        Write-Host "[$index/$($sidecars.Count)] $($sidecar.Name): copied beside $($baseName).7z, hash verified."
        $copied++
    } else {
        Write-Host "[$index/$($sidecars.Count)] MISMATCH $($sidecar.Name): copied file hash differs from repo source."
        $mismatched++
    }
}

$reviewFiles = @('manifest.csv', 'manifest.json', 'cover-discs.dat')
foreach ($name in $reviewFiles) {
    $sourceFile = Join-Path $ExportsDir $name
    if (-not (Test-Path -LiteralPath $sourceFile)) {
        Write-Host "MISMATCH $name : missing from repo exports $ExportsDir"
        $mismatched++
        continue
    }
    $destFile = Join-Path $ReviewDir $name
    $sourceHash = (Get-FileHash -LiteralPath $sourceFile -Algorithm SHA256).Hash
    if ((Test-Path -LiteralPath $destFile) -and
        ((Get-FileHash -LiteralPath $destFile -Algorithm SHA256).Hash -eq $sourceHash)) {
        Write-Host "$name : copy already current in _review, skipped."
        $skipped++
        continue
    }
    Copy-Item -LiteralPath $sourceFile -Destination $destFile -Force
    $destHash = (Get-FileHash -LiteralPath $destFile -Algorithm SHA256).Hash
    if ($destHash -eq $sourceHash) {
        Write-Host "$name : copied to _review, hash verified."
        $copied++
    } else {
        Write-Host "MISMATCH $name : copied file hash differs from repo source."
        $mismatched++
    }
}

Write-Step "Done. Copied: $copied, skipped (already current): $skipped, mismatched: $mismatched"
Write-Step 'Repo exports stay canonical. Rerun this script after any catalog update; never hand-edit the copies.'
if ($mismatched -gt 0) { exit 2 } else { exit 0 }
