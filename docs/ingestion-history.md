# Ingestion history

How the owner's PC Gamer cover-disc stash became the catalog data in
this repo, in the order it happened, with the scripts kept so the
pipeline can be followed, rerun, or adapted. Dates are the days the
steps ran. Numbers are the measured results recorded at each step,
not estimates. Nothing in this pipeline deletes disc data: every
script below is additive, tests before it trusts, and writes review
files a human reads before the next step runs.

The Windows scripts are archived in `scripts/`:

- `scripts/recompress-pc-gamer.ps1`: step 2, per-disc recompress.
- `scripts/scan-pc-gamer.ps1`: step 5, one-command indexer scan.
- `scripts/copy-sidecars-pc-gamer.ps1`: step 6, sidecar copies
  beside the disc archives.

All are ASCII-only PowerShell 5.1, parameterized with defaults
matching the owner's `F:\xfer` layout, and guard-tested for that.
The copies in this repo are byte-identical to the files the owner
ran. The recompress script was archived exactly as run on
2026-12-30, including its parameter defaults, so the history and
the artifact match.

## Step 1: one solid archive (before 2026-12-30)

Input: the stash as it already existed, one 7-Zip archive,
`F:\xfer\PC Gamer.7z`, LZMA2 with a small dictionary (LZMA2:24),
21,680,569,431 bytes packed, holding a `PC Gamer` folder with 45
disc folders named by month and year. Forty folders held disc
images spanning July 1995 to April 2001. Five were empty
(January 1998, March 1999, June 2000, January 2001, February 2005)
and are cataloged as missing placeholders. That reading of the
empty folders is an interpretation, labeled as such in the UI; the
folders themselves only prove a folder was created and left empty.

Every owned folder held disc images only, no extracted file trees:
63 files in total, 21 ISO files and 21 BIN/CUE pairs, 42 disc
images across 40 folders. Two folders held two discs each:
December 1997 (two BIN/CUE pairs) and October 1998 (two ISOs).
Image file timestamps fell on 2024-03-10 to 2024-03-12.

Lesson: a single solid archive is a fine container and a poor
backup unit. Restoring or verifying one disc means reading the
whole 20 GB, and one bad region puts every disc at risk. The fix
was one archive per disc, which is also the unit a catalog sidecar
can travel with.

## Step 2: per-disc recompress (2026-12-30)

Script: `scripts/recompress-pc-gamer.ps1`, run as one line:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\recompress-pc-gamer.ps1'
```

Parameters, with the defaults the owner ran: `-Archive`
(`F:\xfer\PC Gamer.7z`), `-WorkDir` (`F:\xfer\pc-gamer-work`),
`-OutDir` (`F:\xfer\pc-gamer-per-disc`), and `-SevenZip`
(`C:\Program Files\7-Zip\7z.exe`). Point them elsewhere to adapt
the script to another stash; the defaults are one person's layout,
not a requirement.

What it does, in five logged steps:

1. Lists the archive contents to `_review\archive-listing.txt`.
2. Tests the original archive end to end and stops before
   extraction if the test fails. A backup pipeline that extracts
   from an untested source builds on sand.
3. Extracts to `pc-gamer-work\extracted`, leaving an
   `.extract-complete` marker so a rerun skips extraction. A
   free-space check runs first: about 55 GB before extraction,
   about 25 GB once extraction is done.
4. Recompresses each disc folder into its own archive at
   `-t7z -mx=9 -m0=LZMA2 -md=128m -ms=on -mmt=on`, skipping
   outputs that already exist, testing each new archive, and
   hashing it with SHA-256. Empty folders are logged as
   `missing-empty` and skipped, never treated as failures.
5. Writes the review files: `_review\manifest.csv` (one row per
   folder: status, source files and bytes, archive bytes, ratio,
   SHA-256, test result), `_review\summary.txt`, and
   `_review\recompress.log`.

Safety properties: it deletes nothing, the original archive and
the extracted files are untouched, existing per-disc archives are
skipped rather than overwritten, and progress prints per disc so a
long run never looks frozen. Exit codes: 0 clean, 1 fatal setup
error (archive or 7-Zip missing, low disk space, listing, test, or
extraction failure), 2 finished with per-disc failures.

Measured result of the 2026-12-30 run: original archive test
passed, 40 folders archived, 5 missing-empty, 0 failures, every
per-disc archive test passed. Source total 28,073,021,319 bytes
(26.15 GiB) recompressed to 21,346,092,151 bytes (19.88 GiB), 76%
overall. The per-disc total is 334,477,280 bytes smaller than the
original single solid archive, despite losing cross-disc solid
compression, because the original used a small LZMA2:24 dictionary
and the recompress used `-mx=9` with a 128 MB dictionary.

Lesson: dictionary size beat solid-block sharing here. Per-disc
archives won on size and on restore granularity at the same time,
which settled the backup shape: upload the per-disc archives plus
the `_review` folder to private storage. Ratios also split by
era: 1995 to 1997 discs mostly compressed to 51 to 68% of source,
while 1999 to 2001 discs mostly landed at 86 to 97%, because later
demo installers and video arrived pre-compressed.

## Step 3: exact inventory fold-in (2026-12-30)

Inputs: the step 2 review files (listing, manifest, summary, test
log, recompress log), cross-checked against each other with exact
agreement before anything was transcribed.

Outputs: the catalog's exact layer. Per disc: format (ISO or
BIN/CUE), multi-image flag, filename-derived issue code where the
image filename encodes one (22 discs), and per image file the
exact size, CRC32, and timestamp. Per disc archive: bytes, ratio,
SHA-256, and test result. Approximate sizes from the earlier
screenshot-based catalog were superseded by exact bytes, never
blended with them.

Lesson: the review files are the contract between the Windows
side and the repo side. Small text files a human can upload and
read beat any direct access to the stash, and cross-checking them
against each other caught nothing only because they agreed, which
is the point of checking.

## Step 4: archive.org CRC comparison (2026-12-31)

Inputs: the exact inventory from step 3 (filename, size, CRC32 per
image) and public archive.org item metadata. No disc images were
downloaded and nothing was uploaded.

Method: candidate items were pooled from three sources, the
`pcgamer-cdroms` collection (767 items), the US
`pcgamer-coverdisc-YYYY-MM` series, and
`PCGamer-demo-disc-US-collection`, plus targeted searches, 282
candidate items in total. Each owned image was matched by exact
size and CRC32.

Result across the 42 images: 29 exact matches already on
archive.org, 13 the same disc in a different rip, 0 not found.
Both second discs are exact. All 5 missing placeholders are
available there. The per-disc status and deep links were folded
into the catalog, with different-rip notes kept honest: same size
with a different CRC32 proves the rips differ, not that either is
better.

Lessons: pooling mattered, because any one source alone reports
false gaps; the item named like a collection
(`pc-gamer-demo-disc-collection`) is a single 5-disc item, not the
collection. Contribution verdict: nothing in this stash needs
uploading. Archive.org is a preservation record, public and
takedown-able, not the backup; the per-disc archives in private
storage remain the backup. Disc and sleeve scans are the
contribution existing items most often lack.

## Step 5: indexer scan (2026-12-31)

Script: `scripts/scan-pc-gamer.ps1`, run as one line:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\scan-pc-gamer.ps1'
```

Parameters, with defaults: `-ExtractedDir`
(`F:\xfer\pc-gamer-work\extracted`), `-RepoPath`
(`F:\xfer\cover-disc-catalog`), and `-ReviewDir`
(`F:\xfer\pc-gamer-per-disc\_review`). The script finds Python
(py launcher first, then `python` on PATH), verifies the indexer
and the extracted folders, preflights that disc images exist
somewhere under the extracted folder, then runs the indexer with
live progress. It writes `scan-output.json`, `scan.log`, and
`scan-summary.txt` to the review folder. Nothing in the extracted
folders or archives is deleted or modified, and reruns overwrite
the outputs with a fresh scan. Exit codes: 0 scan clean, 1 setup
error or no disc images found, 2 per-disc errors or zero discs
indexed.

The indexer itself (`disc_catalog/`, standard library only) parses
ISO 9660 and Joliet directory trees by hand, including raw BIN
images, and records per image CRC32, MD5, SHA1, and SHA-256 in one
streaming pass, plus volume label, cue track layout,
sector and padding accounting, the full file tree, heuristic
content classification, and duplicate-file detection across discs
(same-size candidates content-hashed under a 64 MiB cap, method
and counts recorded).

Measured result of the 2026-12-31 run: 40 discs indexed, 85,519
file entries listed inside the images, 0 per-disc errors, about
2.5 minutes. Volume labels recorded for 34 of 40 discs. Cue
parsing confirmed the extra tracks the cue sizes hinted at:
May 1996 has 1 data track plus 2 audio tracks, May 1998 has 1
data plus 3 audio, every other BIN/CUE disc is a single data
track. Duplicate detection found 4,525 distinct file contents
shared across discs, 35,157 occurrences, mostly DirectX,
interface, and installer payload repeated from disc to disc.

Two failures on the way, both kept as lessons:

- Wrapper folder depth. The first scan run found 0 disc folders
  and exited clean, because the extracted archive nests disc
  folders one level deeper than the indexer looked
  (`extracted\PC Gamer\PC Gamer July 1995\...`). A clean-looking
  empty scan is worse than a loud failure. The indexer now
  descends through wrapper folders up to three levels without
  double-counting, an empty scan exits nonzero naming the path
  and expected layout and writes no catalog, and the script
  preflights for disc images and fails if zero discs index.
- Generic image names. The first successful scan reported 52
  discs against the known 45 folders. Nine discs carry generic
  image names (`PC_GAMER.ISO` four times, `Image.iso` five
  times), and merge matching by filename attached the
  December 1995 scan to July 1995 and the August 1996 scan to
  June 1996, consumed both, and left seven real scans as
  duplicate entries. The scan records themselves were intact and
  CRC-identifiable, so the fold-in remapped them by exact image
  identity. Matching now leads with CRC32 plus size, then
  SHA-256, then folder title date, then exact title, and only
  then an image filename unique on both sides. A shared filename
  never decides a match, with a regression test reproducing the
  generic-name case.

## Step 6: catalog, descriptions, and exports (2026-12-31)

Inputs: hand metadata (`data/discs.json`, never overwritten by a
scan; the indexer fills blanks only), the folded scan, the
archive.org status, and the hand-maintained content descriptions
(`data/content-descriptions.json`).

Outputs: `public/catalog.json` with grouped contents summaries
(1,597 top-level rows across the collection), 40 lazy per-disc
full listings under `public/disc-files/`, and the deterministic
exports in `data/exports/`: one JSON sidecar per disc archive,
`manifest.csv` and `manifest.json`, and a clrmamepro-style DAT
with size, CRC32, MD5, and SHA1 for all 63 image files. Exports
regenerate byte-identically from the catalog, guard-tested, so
sidecars, DAT, manifest, and site cannot drift. The sidecars are
meant to sit next to the per-disc archives in private backup
storage, so a single restored disc is self-describing without
this website.

Content descriptions identify cryptic 8.3-era top-level folders
(`BRAIN13`, `BITDATA`, `PUNKGRUB`) with a display title, kind,
confidence (confirmed, likely, unknown), and a basis citing the
evidence. Coverage is 868 of 1,597 rows confirmed or likely,
54.3% of rows and 74.5% of contents bytes. Unidentified folders
keep their on-disc name only; a guess is never presented as fact.

Copying the sidecars beside the archives is its own script,
`scripts/copy-sidecars-pc-gamer.ps1`, run as one line:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\copy-sidecars-pc-gamer.ps1'
```

Parameters, with defaults: `-RepoPath`
(`F:\xfer\cover-disc-catalog`), `-ArchiveDir`
(`F:\xfer\pc-gamer-per-disc`), and `-ReviewDir` (the `_review`
subfolder of the archive folder). It copies each per-disc JSON
sidecar from the repo `data\exports` beside its matching `.7z`
file, plus `manifest.csv`, `manifest.json`, and `cover-discs.dat`
into `_review`. Every sidecar name must match an existing archive
or it is reported as a mismatch. Copies already current by
SHA-256 hash are skipped, stale copies are overwritten, and each
copied file is hash-verified against its repo source. It deletes
nothing, never overwrites an archive, and writes only the
sidecar, manifest, and DAT filenames it owns. Exit codes: 0 every
sidecar matched and verified, 1 setup error, 2 mismatches.

The repo exports stay canonical and guard-tested; the
beside-archive copies are generated so the private backup is
self-describing without the repo or the website. Drift is handled
by rerunning the script after any catalog update, never by
hand-editing a copy. Copy, not move: the repo copy is the record,
the beside-archive copy is the convenience.

Lesson: original disc images are never normalized or converted.
BIN/CUE preserves audio tracks, pregaps, and raw sector data an
ISO conversion drops, and any conversion destroys the checksum
identity that makes a rip verifiable. Metadata travels with the
backup instead; access copies, if ever wanted, are derivatives.

## Rerunning the pipeline

On a fresh machine with the stash archive and this repo:

1. Save both scripts from `scripts/` to a working folder, or run
   them in place and pass path parameters.
2. Run the recompress script. Read the `_review` files before
   trusting the per-disc archives; confirm the original archive
   test passed and failures are zero.
3. Run the scan script against the extracted folders. Read
   `scan-summary.txt`; confirm discs indexed matches the folders
   with content.
4. Fold the scan output into the catalog with the indexer merge,
   regenerate exports with `disc-catalog export-sidecars`, and run
   the full gate before committing.
5. Run the copy-sidecars script so the beside-archive copies match
   the regenerated exports, hash-verified.

The recompress and scan scripts have not been re-run on Windows
since the runs recorded above; the scan script's wrapper-folder
fix and the indexer's on-disc readme extraction are
synthetic-fixture tested and wait on the next real run to be
proven there. The copy-sidecars script is new with this record
and likewise waits on its first Windows run.
