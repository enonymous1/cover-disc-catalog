# scan-pc-gamer.ps1 - one-command indexer scan of the extracted PC Gamer discs.
#
# What it does:
#   1. Finds Python (py launcher first, then python on PATH).
#   2. Verifies the cover-disc-catalog indexer is present in the repo folder.
#   3. Runs the scan over the extracted disc folders with progress output.
#      Each image file gets CRC32, MD5, SHA1, and SHA-256 in one pass;
#      directory trees, volume labels, cue track layouts, sector/padding
#      accounting, and duplicate-file detection are recorded.
#   4. Writes scan-output.json, scan.log, and scan-summary.txt to the
#      review folder. Upload scan-output.json and scan-summary.txt for
#      review; include scan.log if anything failed.
#
# Nothing is deleted or modified in the extracted folders or the archives.
# Safe to rerun: outputs are overwritten with a fresh scan.
#
# The extracted archive nests disc folders one level down
# (extracted\PC Gamer\PC Gamer July 1995\...); the indexer descends
# through wrapper folders to find them. If no disc images are found,
# or the scan indexes zero discs, this script fails loudly instead of
# reporting a clean-looking empty scan.
#
# Exit codes: 0 = scan clean, 1 = setup error (Python, repo, input
# folder missing, or no disc images found), 2 = scan finished with
# per-disc errors or indexed zero discs (see summary).
#
# Run (single line):
#   powershell -ExecutionPolicy Bypass -File 'F:\xfer\scan-pc-gamer.ps1'
# If the repo lives somewhere else, add: -RepoPath 'D:\Code\cover-disc-catalog'

param(
    [string]$ExtractedDir = 'F:\xfer\pc-gamer-work\extracted',
    [string]$RepoPath = 'F:\xfer\cover-disc-catalog',
    [string]$ReviewDir = 'F:\xfer\pc-gamer-per-disc\_review'
)

$ErrorActionPreference = 'Continue'

function Write-Step {
    param([string]$Message)
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "[$stamp] $Message"
}

# 1. Locate Python: py launcher, then python.
$pythonExe = $null
$pythonArgs = @()
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    $pythonExe = $py.Source
    $pythonArgs = @('-3')
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        $pythonExe = $python.Source
    }
}
if (-not $pythonExe) {
    Write-Host 'ERROR: Python not found. Install Python 3.12 or newer from python.org, then rerun.'
    exit 1
}
Write-Step "Python: $pythonExe $($pythonArgs -join ' ')"

# 2. Verify the indexer and the extracted folders are present.
$cliPath = Join-Path $RepoPath 'disc_catalog\cli.py'
if (-not (Test-Path -LiteralPath $cliPath)) {
    Write-Host "ERROR: indexer not found at $cliPath"
    Write-Host 'Extract the cover-disc-catalog zip, then rerun with -RepoPath pointing at that folder.'
    Write-Host "Example: powershell -ExecutionPolicy Bypass -File 'F:\xfer\scan-pc-gamer.ps1' -RepoPath 'D:\Code\cover-disc-catalog'"
    exit 1
}
if (-not (Test-Path -LiteralPath $ExtractedDir)) {
    Write-Host "ERROR: extracted disc folder not found: $ExtractedDir"
    Write-Host 'Run recompress-pc-gamer.ps1 first, or pass -ExtractedDir with the right path.'
    exit 1
}
$metadataPath = Join-Path $RepoPath 'data\discs.json'
if (-not (Test-Path -LiteralPath $metadataPath)) {
    Write-Host "ERROR: catalog metadata not found at $metadataPath"
    exit 1
}

# Preflight: there must be disc images somewhere under the extracted
# folder (wrapper folders included). Zero images means the path or the
# extraction layout is wrong; say so now instead of scanning nothing.
$imageFiles = @(Get-ChildItem -LiteralPath $ExtractedDir -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -in '.iso', '.bin', '.cue' })
if ($imageFiles.Count -eq 0) {
    Write-Host "ERROR: no disc images (.iso, .bin, .cue) found under $ExtractedDir"
    Write-Host 'Expected disc folders containing disc images, for example:'
    Write-Host "  $ExtractedDir\PC Gamer\PC Gamer July 1995\PC_GAMER.ISO"
    Write-Host 'Check the extracted folder path, or pass -ExtractedDir with the right path.'
    exit 1
}
Write-Step "Found $($imageFiles.Count) disc image file(s) under $ExtractedDir"

if (-not (Test-Path -LiteralPath $ReviewDir)) {
    New-Item -ItemType Directory -Path $ReviewDir -Force | Out-Null
}
$scanOut = Join-Path $ReviewDir 'scan-output.json'
$scanLog = Join-Path $ReviewDir 'scan.log'
$scanSummary = Join-Path $ReviewDir 'scan-summary.txt'

Write-Step "Scanning $ExtractedDir"
Write-Step 'This reads every disc image once for hashing; expect a few minutes. Progress prints per disc.'
$started = Get-Date

# Run from the repo folder so "python -m disc_catalog" resolves without
# any install step. Tee-Object keeps the console live and writes the log.
Push-Location $RepoPath
try {
    & $pythonExe @pythonArgs -m disc_catalog scan $ExtractedDir --metadata $metadataPath --out $scanOut 2>&1 |
        Tee-Object -FilePath $scanLog
    $scanExit = $LASTEXITCODE
} finally {
    Pop-Location
}
$elapsed = [math]::Round(((Get-Date) - $started).TotalMinutes, 1)
Write-Step "Scan finished in $elapsed minute(s), indexer exit code $scanExit."

# 3. Summary from the scan output JSON.
$summaryLines = @()
$summaryLines += 'PC Gamer disc scan summary'
$summaryLines += "Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$summaryLines += "Extracted folder: $ExtractedDir"
$summaryLines += "Scan output: $scanOut"
$summaryLines += "Indexer exit code: $scanExit"
$discErrors = 0
$indexedCount = 0
if (Test-Path -LiteralPath $scanOut) {
    try {
        $catalog = Get-Content -LiteralPath $scanOut -Raw | ConvertFrom-Json
        $discs = @($catalog.discs)
        $owned = @($discs | Where-Object { $_.status -eq 'owned' })
        $indexed = @($discs | Where-Object { $_.indexed })
        $indexedCount = $indexed.Count
        $fileCount = 0
        foreach ($disc in $discs) { $fileCount += @($disc.files).Count }
        $summaryLines += "Discs in catalog: $($discs.Count) (owned $($owned.Count))"
        $summaryLines += "Discs indexed: $($indexed.Count)"
        $summaryLines += "Files listed inside images: $fileCount"
        $summaryLines += "Duplicate files across discs: $(@($catalog.duplicate_files).Count)"
        foreach ($disc in $discs) {
            $errors = @($disc.scan_errors)
            if ($errors.Count -gt 0) {
                $discErrors += $errors.Count
                foreach ($err in $errors) {
                    $summaryLines += "ERROR $($disc.title): $err"
                }
            }
        }
        foreach ($err in @($catalog.scan_errors)) {
            if ($err) {
                $discErrors += 1
                $summaryLines += "ERROR $err"
            }
        }
        $summaryLines += "Per-disc errors: $discErrors"
    } catch {
        $summaryLines += "Could not parse scan output JSON: $($_.Exception.Message)"
        $discErrors += 1
    }
} else {
    $summaryLines += 'Scan output JSON was not written; see scan.log.'
    $discErrors += 1
}
$summaryLines += 'Nothing was deleted. Upload scan-output.json and scan-summary.txt for review.'
$summaryLines | Set-Content -LiteralPath $scanSummary -Encoding ASCII
$summaryLines | ForEach-Object { Write-Host $_ }

if ($indexedCount -eq 0) {
    Write-Host 'ERROR: scan indexed zero discs. That is a failure, not a clean scan.'
    Write-Host "Checked $ExtractedDir; expected disc folders containing .iso or .bin/.cue files,"
    Write-Host 'for example extracted\PC Gamer\PC Gamer July 1995\PC_GAMER.ISO.'
    Write-Host 'Include scan.log and scan-summary.txt with the upload so the layout can be checked.'
    exit 2
}
if ($scanExit -ne 0 -or $discErrors -gt 0) {
    Write-Host 'Scan completed with errors; include scan.log with the upload.'
    exit 2
}
Write-Host 'Scan clean. Upload scan-output.json and scan-summary.txt from the review folder.'
exit 0
