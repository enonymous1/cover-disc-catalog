param(
    [string]$Archive = 'F:\xfer\PC Gamer.7z',
    [string]$WorkDir = 'F:\xfer\pc-gamer-work',
    [string]$OutDir = 'F:\xfer\pc-gamer-per-disc',
    [string]$SevenZip = 'C:\Program Files\7-Zip\7z.exe'
)

$ErrorActionPreference = 'Continue'
$ReviewDir = Join-Path $OutDir '_review'
$ExtractDir = Join-Path $WorkDir 'extracted'
$LogFile = Join-Path $ReviewDir 'recompress.log'
$ListingFile = Join-Path $ReviewDir 'archive-listing.txt'
$ManifestFile = Join-Path $ReviewDir 'manifest.csv'
$SummaryFile = Join-Path $ReviewDir 'summary.txt'

function Write-Log {
    param([string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line -Encoding ascii
}

New-Item -ItemType Directory -Force -Path $ReviewDir | Out-Null
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

if (-not (Test-Path -LiteralPath $Archive)) { Write-Log "ERROR: archive not found: $Archive"; exit 1 }
if (-not (Test-Path -LiteralPath $SevenZip)) { Write-Log "ERROR: 7-Zip not found: $SevenZip"; exit 1 }

$root = [System.IO.Path]::GetPathRoot($WorkDir)
$freeGB = [math]::Round(([System.IO.DriveInfo]::new($root)).AvailableFreeSpace / 1GB, 1)
$extractDone = Test-Path -LiteralPath (Join-Path $ExtractDir '.extract-complete')
$needGB = if ($extractDone) { 25 } else { 55 }
Write-Log "Archive: $Archive"
Write-Log "Free space on $root : $freeGB GB (need about $needGB GB)"
if ($freeGB -lt $needGB) { Write-Log 'ERROR: not enough free space. Nothing was changed.'; exit 1 }

Write-Log 'Step 1 of 5: listing archive contents for review...'
& $SevenZip l -slt $Archive | Out-File -LiteralPath $ListingFile -Encoding utf8
if ($LASTEXITCODE -ne 0) { Write-Log "ERROR: listing failed, exit code $LASTEXITCODE"; exit 1 }
Write-Log "Listing written: $ListingFile"

Write-Log 'Step 2 of 5: testing the original archive (reads all 20.1 GB)...'
& $SevenZip t $Archive | Out-File -LiteralPath (Join-Path $ReviewDir 'archive-test.txt') -Encoding utf8
if ($LASTEXITCODE -ne 0) { Write-Log "ERROR: original archive test failed, exit code $LASTEXITCODE. Stopping before extraction."; exit 1 }
Write-Log 'Original archive test passed.'

if ($extractDone) {
    Write-Log 'Step 3 of 5: extraction already done, skipping.'
} else {
    Write-Log 'Step 3 of 5: extracting to work folder (about 26.1 GB)...'
    New-Item -ItemType Directory -Force -Path $ExtractDir | Out-Null
    & $SevenZip x $Archive "-o$ExtractDir" -y
    if ($LASTEXITCODE -ne 0) { Write-Log "ERROR: extraction failed, exit code $LASTEXITCODE"; exit 1 }
    New-Item -ItemType File -Force -Path (Join-Path $ExtractDir '.extract-complete') | Out-Null
    Write-Log 'Extraction complete.'
}

$discRoot = Join-Path $ExtractDir 'PC Gamer'
if (-not (Test-Path -LiteralPath $discRoot)) { $discRoot = $ExtractDir }
$folders = Get-ChildItem -LiteralPath $discRoot -Directory | Sort-Object Name
Write-Log ("Step 4 of 5: recompressing {0} disc folders, one archive each..." -f $folders.Count)

$rows = @()
$failures = 0
$index = 0
foreach ($folder in $folders) {
    $index++
    $files = Get-ChildItem -LiteralPath $folder.FullName -Recurse -File
    $sourceBytes = ($files | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $sourceBytes) { $sourceBytes = 0 }
    if ($files.Count -eq 0) {
        Write-Log "[$index/$($folders.Count)] $($folder.Name): empty folder, logged as missing, skipped."
        $rows += [pscustomobject]@{ Disc = $folder.Name; Status = 'missing-empty'; SourceFiles = 0; SourceBytes = 0; ArchiveBytes = 0; RatioPct = ''; Sha256 = ''; TestResult = '' }
        continue
    }
    $safeName = $folder.Name -replace '[\\/:*?"<>|]', '-'
    $outFile = Join-Path $OutDir ($safeName + '.7z')
    if ((Test-Path -LiteralPath $outFile) -and ((Get-Item -LiteralPath $outFile).Length -gt 0)) {
        Write-Log "[$index/$($folders.Count)] $($folder.Name): archive exists, skipping compression."
    } else {
        Write-Log "[$index/$($folders.Count)] $($folder.Name): compressing $($files.Count) file(s), $([math]::Round($sourceBytes / 1MB, 1)) MB..."
        & $SevenZip a -t7z -mx=9 -m0=LZMA2 -md=128m -ms=on -mmt=on $outFile $folder.FullName
        if ($LASTEXITCODE -ne 0) {
            Write-Log "ERROR: compression failed for $($folder.Name), exit code $LASTEXITCODE"
            $failures++
            $rows += [pscustomobject]@{ Disc = $folder.Name; Status = 'compress-failed'; SourceFiles = $files.Count; SourceBytes = $sourceBytes; ArchiveBytes = 0; RatioPct = ''; Sha256 = ''; TestResult = '' }
            continue
        }
    }
    Write-Log "[$index/$($folders.Count)] $($folder.Name): testing new archive..."
    & $SevenZip t $outFile | Out-Null
    $testResult = if ($LASTEXITCODE -eq 0) { 'pass' } else { 'FAIL' }
    if ($testResult -eq 'FAIL') { $failures++ }
    $archiveBytes = (Get-Item -LiteralPath $outFile).Length
    $hash = (Get-FileHash -LiteralPath $outFile -Algorithm SHA256).Hash
    $ratio = if ($sourceBytes -gt 0) { [math]::Round(100 * $archiveBytes / $sourceBytes, 1) } else { '' }
    Write-Log "[$index/$($folders.Count)] $($folder.Name): done, $([math]::Round($archiveBytes / 1MB, 1)) MB ($ratio%), test $testResult"
    $rows += [pscustomobject]@{ Disc = $folder.Name; Status = 'archived'; SourceFiles = $files.Count; SourceBytes = $sourceBytes; ArchiveBytes = $archiveBytes; RatioPct = $ratio; Sha256 = $hash; TestResult = $testResult }
}

Write-Log 'Step 5 of 5: writing manifest and summary for review...'
$rows | Export-Csv -LiteralPath $ManifestFile -NoTypeInformation -Encoding ascii
$archived = $rows | Where-Object { $_.Status -eq 'archived' }
$missing = $rows | Where-Object { $_.Status -eq 'missing-empty' }
$totalSource = ($archived | Measure-Object -Property SourceBytes -Sum).Sum
$totalArchive = ($archived | Measure-Object -Property ArchiveBytes -Sum).Sum
$originalHash = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash
$summary = @(
    "PC Gamer per-disc recompress summary"
    "Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    "Original archive: $Archive"
    "Original size bytes: $((Get-Item -LiteralPath $Archive).Length)"
    "Original SHA256: $originalHash"
    "Disc folders total: $($folders.Count)"
    "Archived: $($archived.Count)"
    "Missing (empty folders): $($missing.Count)"
    "Failures: $failures"
    "Source total GB: $([math]::Round($totalSource / 1GB, 2))"
    "Per-disc archives total GB: $([math]::Round($totalArchive / 1GB, 2))"
    "Overall ratio pct: $([math]::Round(100 * $totalArchive / $totalSource, 1))"
    "Output folder: $OutDir"
    "Nothing was deleted. Original archive and extracted files are untouched."
)
$summary | Out-File -LiteralPath $SummaryFile -Encoding ascii
$summary | ForEach-Object { Write-Log $_ }
Write-Log "For review, upload these three small files: $SummaryFile ; $ManifestFile ; $ListingFile"
if ($failures -gt 0) { exit 2 } else { exit 0 }
