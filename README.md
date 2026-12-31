# Cover Disc Catalog

[![CI and Pages](https://github.com/enonymous1/cover-disc-catalog/actions/workflows/pages.yml/badge.svg)](https://github.com/enonymous1/cover-disc-catalog/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A searchable catalog of magazine cover discs: what demos, extras, and
patches were on each disc, plus the full file listing once a disc image
has been indexed. Downloads live on the Internet Archive. This project
hosts metadata and links only, never disc images.

**Live demo:** https://enonymous1.github.io/cover-disc-catalog/
(GitHub Pages, deployed by GitHub Actions) ·
**Repo:** https://github.com/enonymous1/cover-disc-catalog

**Stack, in job-post words:** Python 3.12 data pipeline and CLI,
ISO 9660 and raw BIN parsing, schema validation, TypeScript, React 19, Vite,
static site generation for GitHub Pages, Vitest and pytest test
suites, GitHub Actions CI/CD, accessibility checked with axe.

## Screenshots

Desktop, light and dark, collection catalog loaded:

<p>
  <a href="screenshots/desktop-light.png"><img src="screenshots/desktop-light.png" alt="Cover Disc Catalog home page, desktop, light theme" width="49%"></a>
  <a href="screenshots/desktop-dark.png"><img src="screenshots/desktop-dark.png" alt="Cover Disc Catalog home page, desktop, dark theme" width="49%"></a>
</p>

Mobile (Pixel 7 device descriptor), light and dark:

<p>
  <a href="screenshots/mobile-light.png"><img src="screenshots/mobile-light.png" alt="Cover Disc Catalog home page, mobile, light theme" width="32%"></a>
  <a href="screenshots/mobile-dark.png"><img src="screenshots/mobile-dark.png" alt="Cover Disc Catalog home page, mobile, dark theme" width="32%"></a>
</p>

List view, desktop and mobile (Pixel 7), dark. The grid/list choice
is remembered; both views show the same filtered discs:

<p>
  <a href="screenshots/list-desktop-dark.png"><img src="screenshots/list-desktop-dark.png" alt="Cover Disc Catalog list view, desktop, dark theme" width="64%"></a>
  <a href="screenshots/list-mobile-dark.png"><img src="screenshots/list-mobile-dark.png" alt="Cover Disc Catalog list view, mobile, dark theme" width="32%"></a>
</p>

Disc detail view, dark, July 1995 Demos and Extras as title cards
with identified folders and curated links:

<p>
  <a href="screenshots/detail-desktop-dark.png"><img src="screenshots/detail-desktop-dark.png" alt="Disc detail page for PC Gamer July 1995 showing Demos and Extras title cards with monogram tiles and MobyGames links, desktop, dark theme" width="80%"></a>
</p>

Screenshot device, viewport, DPR, touch, and user agent details are
recorded in `screenshots/manifest.json` and guard-tested.

## The problem

Cover discs are a time capsule with no index. The discs themselves are
preserved elsewhere (the Internet Archive holds hundreds of PC Gamer
demo discs), and a personal stash is best backed up privately. What is
missing is a fast answer to "which disc had that demo, and what else was
on it?" This project is that index: a Python pipeline that reads ISO
images and hand-written metadata, and a static React viewer over the
result.

## Architecture

- **Python indexer, standard library only** (`disc_catalog/`). Parses
  ISO 9660 primary and Joliet supplementary volume descriptors and the
  directory tree by hand, including multi-sector directories and
  both-endian fields, in plain ISO images and in raw BIN images
  (2352-byte Mode 1 and Mode 2 Form 1 sectors; audio tracks and Mode 2
  Form 2 are not interpreted). Scans disc folders holding ISO or
  BIN/CUE pairs, including multi-image folders, inventories every image
  file with size and SHA-256, classifies files heuristically by
  extension and path (installer, patch, video, audio, docs, archive,
  image, executable, library, config, game-data, other), extracts
  on-disc readme text (README, FILE_ID.DIZ, and kin at the top level
  or one folder deep) for the next scan to quote verbatim, and prints
  progress as it scans. Rock
  Ridge names are not parsed; discs that only carry Rock Ridge fall
  back to plain ISO 9660 names.
- **Hand metadata is never overwritten.** `data/discs.json` holds the
  human facts (issue, date, status, demos, extras, patches, archive
  link, notes) plus the exact image inventory transcribed from the
  owner's archive listing and recompress manifest, and the folded-in
  scan record. The indexer matches scans to hand records by exact
  image identity (CRC32 plus size), then SHA-256, then folder title
  date, and only then by an image filename that is unique on both
  sides; generic names such as `PC_GAMER.ISO` and `Image.iso` repeat
  across discs and must never decide a match. It fills blanks only.
  Re-running a scan preserves every hand-typed field exactly. This is
  tested, not just intended.
- **One data contract.** The indexer emits `public/catalog.json`
  (schema_version 4, deterministic sorted output, validated before it
  is written: bad dates and duplicate ids fail loud, duplicate hashes
  are flagged as warnings and kept as separate entries). The viewer
  reads that file plus one lazy per-disc listing JSON on request.
- **Content descriptions, confidence labeled.**
  `data/content-descriptions.json` is a hand-maintained mapping from
  cryptic 8.3-era top-level folder names (`BRAIN13`, `BITDATA`,
  `PUNKGRUB`) to display titles with a kind, a confidence
  (confirmed, likely, unknown), and a basis note citing the evidence:
  file paths inside the folder first, then archive.org disc lists,
  then titles plainly encoded in the folder name. A guess is never
  presented as fact, likely and unknown stay labeled in the UI, and
  unidentified folders get no entry. The mapping is authoritative on
  rebuild; scan-extracted on-disc readme text fills its own field
  and never overwrites a hand description.
- **Derived Demos, Extras, and Patches for every disc.** Only April
  2001 and November 1996 ever had hand-entered lists; the other 38
  owned discs now derive theirs from identified contents (demo and
  full-game kinds to Demos, other and video to Extras, patch to
  Patches; interface, redistributable, and docs entries are disc
  plumbing and stay in the contents summary only). Hand lists stay
  authoritative and are never merged with derived ones, since on
  those two discs derivation mostly duplicates them. Likely
  identifications stay labeled likely, unidentified entries are
  excluded but counted in a per-disc coverage note, so a short list
  reads as a floor, not a sparse disc. Collection-wide the derived
  lists hold 192 demos, 318 extras, and 39 patch entries; with the
  two hand lists the effective totals are 216, 318, and 44.
- **Curated title links.** Confirmed titles carry one external link
  where a canonical page exists: MobyGames first, then
  PCGamingWiki, then Wikipedia, verified live on 2026-12-31. Of 121
  confirmed mapping entries, 93 link out (86 MobyGames, 7
  Wikipedia, 91 unique URLs); the other 28 are generic disc
  plumbing (readmes, icons, bundles) or ambiguous titles (an
  undated FIFA, Golf Pro, Need for Speed) and carry no link rather
  than a guessed one. Likely and unknown titles never link. Links
  open in a new tab with the source named, and the site CSP still
  fetches nothing external. There is no CI link checker: MobyGames
  bot-blocks automated fetches, so a checker would cry wolf; links
  are re-verified by hand when the mapping changes. Entries render
  as title cards with generated monogram tiles (initials,
  deterministic palette variant) and generic kind icons; no box
  art, screenshots, brand logos, or hotlinked images anywhere.
- **Static React viewer** (Vite, TypeScript strict, plain CSS, no
  router or state library). Search across titles, demos, extras,
  patches, file paths, image filenames, issue codes, and identified
  contents titles; filter by year, content type, and owned/missing
  status; grid or compact sortable table view of the same filtered
  discs, remembered in localStorage; a year timeline built from the
  catalog data; hash routes (`#/disc/<id>`) so disc links are
  shareable on GitHub Pages, with chronological prev/next navigation
  on detail pages. Light, Dark, and Auto themes follow the operating
  system live in Auto, with the stored value being the mode.
- **No backend, no database, on purpose.** The catalog changes when a
  scan runs, not when a visitor arrives. A database and API would add
  hosting cost, auth surface, and uptime duty to serve a JSON file.
  The honest high-signal proof for this project is the data pipeline
  and the typed frontend, not a server bolted on for keywords. The
  same reasoning rules out a Go or Rust service or an MCP server here:
  nothing in the problem needs them.
- **Privacy and rights by construction.** Disc images are gitignored
  and CI fails if one is ever tracked. The built site only talks to its
  own origin (a build-time CSP enforces `connect-src 'self'`), and
  download links point out to the Internet Archive.

## Proof

Numbers from the gate run that produced v0.6.2, not aspirations:

- Python: Ruff lint and format check clean, 84 pytest tests passing,
  including synthetic ISO 9660 and raw BIN fixtures built in-test (no
  binary fixtures, no real disc images in the repo),
  merge-preservation, duplicate-hash, and schema validation tests.
- Web: TypeScript strict typecheck clean, 54 Vitest tests passing
  (search, filter, sort, stats, timeline, theme logic, external-link,
  app-shell, screenshot-manifest, favicon, grid/list parity, table
  sorting, and description guards), Vite production build
  with content-hashed JS and CSS assets. The app shell (frozen header
  and slim footer, main content scrolls) was verified by browser
  measurement on desktop and Pixel 7 viewports, not screenshots alone.
- Accessibility: axe (WCAG 2.0/2.1 A and AA) reports zero violations
  across the seven screenshot states (grid and list, desktop and
  Pixel 7, detail), and the capture script fails if any request
  leaves localhost, if the page overflows horizontally, if a table
  needs horizontal scrolling, or if a nested scroll box returns.
- Collection catalog: 45 entries (40 owned, 5 missing), 32 demos
  hand-cataloged across two discs plus derived Demos/Extras/Patches
  lists on all 40 owned discs (192/318/39 derived entries) and 93
  curated title links, 63 exact image files inventoried,
  and all 40 owned discs indexed by the 2026-12-31 scan: 85,519 file
  entries listed inside the images, every image carrying CRC32, MD5,
  SHA1, and SHA-256. The catalog JSON is 1.2 MB raw, about 100 KB
  gzipped, because it carries grouped contents summaries with
  descriptions; the full listings are 40 lazy per-disc JSON files
  (22 MB raw total, loaded only from a detail page on request).
- Descriptions: 269 mapping entries identify 868 of 1,597 top-level
  rows as confirmed (472 rows, 47.4% of contents bytes) or likely
  (396 rows, 27.0% of bytes), so 54.3% of rows and 74.5% of bytes
  carry a real title. Another 148 rows are honest unknown demo
  folders matched by name pattern; 581 rows (13.5% of bytes) stay
  unidentified with their on-disc name only. Examples: `BRAIN13` is
  the Brain Dead 13 demo, `BITDATA` is The Journeyman Project 2:
  Buried in Time, `PUNKGRUB` is Necrobius, `HODJPODJ` is Hodj 'n'
  Podj, each with its basis recorded in the mapping.
- Classification: widening the heuristic categories (game-data,
  library, config, InstallShield payloads, more media extensions)
  cut the residual other bucket from 55,981 of 81,325 files (68.8%,
  37.3% of bytes) to 16,146 (19.9%, 12.7% of bytes). Category chips
  on detail pages are real filter buttons over the top-level rows.

## Collection data and provenance

The full pipeline, in order with inputs, outputs, and lessons, is
recorded in [docs/ingestion-history.md](docs/ingestion-history.md),
and the Windows scripts that ran it are archived in `scripts/`
(see Ingestion scripts below) so the ingestion can be followed or
adapted.

The shipped catalog is the owner's real stash, built on 2026-12-30
from a 7-Zip listing export of one existing archive, `PC Gamer.7z`
(LZMA2:24 solid, 63 files, 21,680,569,431 bytes packed), plus the
manifest from recompressing it into one archive per disc. Inside are
45 disc folders named by month and year: 40 with content, spanning
July 1995 to April 2001, and 5 empty folders (January 1998, March
1999, June 2000, January 2001, February 2005) cataloged as missing
placeholders. That reading of the empty folders is an interpretation,
labeled as such in the UI.

Every owned folder holds disc images only, no extracted file trees:
20 folders with ISO images and 20 with BIN/CUE pairs. Two folders
hold two discs each: December 1997 (`PCG3_9_1` plus `RBSII1`, both
BIN/CUE) and October 1998 (`PCGAMER4_4.ISO` plus `PCGAMER4_4B.ISO`).
Image filenames often encode volume and issue (`PCG5_7`,
`PCGAMER3_12`, `PCGAMER4_1A` for July 1998, suggesting a disc A);
the catalog records those verbatim as filename-derived issue codes
for 22 discs. Where the filename carries no code, the matched
Internet Archive item usually does (`1995-07_Disc_8.iso`), and the
catalog derives the code from it for 21 more discs, labeled
archive.org-derived wherever it is shown; July 1995 is Disc 8. CUE files run 72 to 76 bytes except May 1996 (197
bytes) and May 1998 (267 bytes), suggesting extra tracks; sizes are
recorded, track contents are not asserted. Image file timestamps
fall on 2024-03-10 to 2024-03-12.

Exact totals: 28,073,021,319 source bytes (26.15 GiB) recompressed
per disc to 21,346,092,151 bytes (19.88 GiB), 76% overall, with every
per-disc archive tested and SHA-256 hashed. That total is smaller
than the original single solid archive despite losing cross-disc
solid compression, because the original used a small LZMA2:24
dictionary and the recompress used `-mx=9` with a 128 MB dictionary.
Ratios split by era: 1995 to 1997 discs mostly compress to 51 to 68%
of source, while 1999 to 2001 discs mostly land at 86 to 97%, as
demo installers and media arrived pre-compressed. The owner's 7-Zip
is 22.01 (2022); updating it is suggested, not a blocker.

## Full scan (2026-12-31)

The owner ran the one-command scan over the extracted images: 40
discs indexed, 85,519 file entries listed, 0 per-disc errors, about
2.5 minutes. Every image CRC32 and size cross-checked against the
archive listing record. Volume labels are recorded for 34 of 40
discs (the rest carry none the parser could read, recorded as null).
Cue parsing confirms the extra tracks the cue sizes hinted at: May
1996 has 1 data track plus 2 audio tracks, May 1998 has 1 data plus
3 audio; every other BIN/CUE disc is a single data track.

The first scan output reported 52 discs, and reconciling that
against the known 45 folders found a real merge bug: nine discs
carry generic image names (`PC_GAMER.ISO` four times, `Image.iso`
five times), and filename matching attached the December 1995 scan
to July 1995 and the August 1996 scan to June 1996, consumed both,
and left seven real scans as duplicate entries. Every extra entry
was accounted for by name, the underlying scan records were intact
and CRC-identifiable, and the fold-in remapped them by exact image
identity. Matching now leads with CRC32 plus size and never lets a
shared filename decide, with a regression test reproducing the
generic-name case. The folded catalog is 45 discs.

Duplicate detection found 4,525 distinct file contents shared
across discs, 35,157 occurrences in total, from 57,040 same-size
candidates content-hashed under the 64 MiB cap (0 candidates over
the cap, so the method covered every same-size candidate). The
shared mass is installer and redistributable payload: DirectX
driver trees repeated inside demo folders, the ELINK magazine
interface, AOL and Acrobat installers. The most widespread single
file is a DirectX display driver INI appearing 144 times across 21
discs; the largest shared file is a 21 MB AOL `SETUP.EXE` on 6
discs. The catalog ships this as a summary with examples; the full
duplicate list stays in the scan output.

Listing granularity is explicit, not truncated: the catalog carries
per-disc contents summaries (category totals plus one row per
top-level folder or root file, 1,597 rows across the collection,
each row with its category names, description, and on-disc readme
text once a rescan populates it), and each full per-file listing
ships as a lazy `public/disc-files/<id>.json` loaded from the
detail page on request, filterable and sortable by name, size,
modified date, and category in the browser with the render capped
and labeled. Search covers top-level contents names and identified
titles collection-wide; deep path search lives in the loaded
listing. Counts reconcile in the labels themselves: entries indexed
means files plus folders (July 1995: 2,569 entries, 2,471 files
plus 98 folders), guard-tested for every disc.

Demo, extra, and patch lists are hand-cataloged for two discs,
November 1996 (issue 2.10) and April 2001 (issue 7.1),
transcribed from the Internet Archive collection page,
https://archive.org/details/pc-gamer-demo-disc-collection
Those hand lists stay authoritative. The other 38 owned discs
derive their lists from identified contents (216 demos, 318
extras, and 44 patches effective collection-wide), with likely
identifications labeled and unidentified folders counted in a
per-disc coverage note, never given invented names.

## Internet Archive comparison (2026-12-31)

Every owned image was compared against public archive.org item
metadata by exact size and CRC32. Candidates were pooled from the
`pcgamer-cdroms` collection (767 items), the cleaner US
`pcgamer-coverdisc-YYYY-MM` series (mostly in `cdromimages`), and
`PCGamer-demo-disc-US-collection`, plus targeted searches; pooling
matters, because any one source alone reports false gaps. Result
across the 42 images: 29 exact matches (bit-identical to a file
already there, which validates those rips), 13 same disc in a
different rip, and 0 not found. Both second discs are exact. Eleven
of the different rips differ only in CRC32 at identical size, which
proves the rips differ, not that either is better; the two size
differences (May 1996, October 1998 disc 1) favor the archive.org
copy. All 5 missing discs are available there, and each disc page
deep-links to its specific item. Contribution verdict: nothing in
this stash needs uploading. The useful contribution would be disc
and sleeve scans, which existing items most often lack, or alternate
rips paired with dump logs. Archive.org is public and takedown-able,
so it is a preservation record, not the backup; the per-disc
archives in private storage remain the backup.

## Ingestion scripts

Three Windows PowerShell scripts in `scripts/` carry the stash
from one solid archive to a self-describing per-disc backup. All
are ASCII-only, PowerShell 5.1, parameterized with defaults
matching the owner's `F:\xfer` layout, delete nothing, print
progress, and are guard-tested. The step-by-step record, with
measured results and lessons, is
[docs/ingestion-history.md](docs/ingestion-history.md).

`scripts/recompress-pc-gamer.ps1` (archived byte-identical to the
file run on 2026-12-30) lists and tests the original solid
archive, stops before extraction if the test fails, extracts,
recompresses each disc folder into its own tested, SHA-256 hashed
archive, skips existing outputs, and writes the `_review` listing,
manifest, and summary. Exit 0 clean, 1 fatal setup error, 2
per-disc failures:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\recompress-pc-gamer.ps1'
```

`scripts/scan-pc-gamer.ps1` runs the indexer over the extracted
disc folders in one command, writing `scan-output.json`,
`scan.log`, and `scan-summary.txt` to the review folder. Exit 0
clean, 1 setup error or no disc images found, 2 per-disc errors
or zero discs indexed:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\scan-pc-gamer.ps1'
```

`scripts/copy-sidecars-pc-gamer.ps1` copies the generated exports
beside the disc archives so the backup folder is self-describing:
each per-disc JSON sidecar next to its matching `.7z`, plus
`manifest.csv`, `manifest.json`, and `cover-discs.dat` into the
`_review` subfolder. The repo `data/exports/` copies stay
canonical and guard-tested; the beside-archive copies are
generated, hash-verified against the repo source on every run,
and never hand-edited. Rerun the script after any catalog update.
It overwrites only its own sidecar copies, never archives, and
exits nonzero on mismatch. Exit 0 all matched and verified, 1
setup error, 2 mismatches:

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\copy-sidecars-pc-gamer.ps1'
```

Save each script to `F:\xfer\` first, or run it from the repo and
pass path parameters (`-Archive`, `-WorkDir`, `-OutDir`,
`-ExtractedDir`, `-RepoPath`, `-ArchiveDir`) for a different
layout.

## Run the indexer

Windows, PowerShell, one line at a time from the repo root:

```powershell
py -m pip install -e ".[dev]"
```

```powershell
disc-catalog scan "F:\xfer\pc-gamer-work\extracted" --metadata data\discs.json --out public\catalog.json
```

The scan descends through wrapper folders to find disc folders (the extracted archive nests them at `extracted\PC Gamer\PC Gamer July 1995\...`), searching up to three levels below the given folder without double-counting nested images. Loose ISO or BIN images work too. If no disc folders or images are found, the scan fails with a nonzero exit naming the path checked and the expected layout, and writes no catalog: an empty scan never reads as success. The scan prints each disc folder and image as it hashes and parses it. Each image file gets CRC32 (the archive.org comparison key), MD5 and SHA1 (carried because DAT files use them), and SHA-256 (the integrity record) in one streaming pass, plus cue track layout and sector/padding accounting. A malformed cue or unparseable tree is recorded per disc in `scan_errors` and never aborts the run.

One-command Windows scan of the extracted stash, no install step (the script finds Python, verifies the repo, and writes `scan-output.json`, `scan.log`, and `scan-summary.txt` to the review folder; exit 0 clean, 1 setup error or no disc images found, 2 per-disc errors or zero discs indexed):

```powershell
powershell -ExecutionPolicy Bypass -File 'F:\xfer\scan-pc-gamer.ps1'
```

Save `scripts/scan-pc-gamer.ps1` to `F:\xfer\scan-pc-gamer.ps1` first; add `-RepoPath` if the repo is not at `F:\xfer\cover-disc-catalog`. Upload `scan-output.json` and `scan-summary.txt` for review. To rebuild the
collection catalog from hand metadata only:

```powershell
disc-catalog build --metadata data\discs.json --out public\catalog.json
```

To check an existing catalog against the schema:

```powershell
disc-catalog validate public\catalog.json
```

Matching rules, in order: exact image identity (CRC32 plus size on
any image file), then SHA-256, then folder title date (`PC Gamer Oct
1995` matches the 1995-10 hand record), then exact title, and only
then an image filename that is unique on both sides. Generic names
shared by several discs never decide a match. Hand discs with no scan stay in the catalog as not indexed yet.
Scanned discs with no hand record are added with their volume label as
the title, ready for hand metadata to be written for them.

## Sidecars, manifest, and DAT

Original disc images are never normalized or converted: BIN/CUE preserves audio tracks, pregaps, and raw sector data an ISO conversion drops, and any conversion destroys the checksum identity that makes a rip verifiable. Access copies, if ever wanted, are derivatives; originals stay bit-perfect.

Instead, metadata travels with the backup. One export from the catalog data generates, deterministically (same catalog in, byte-identical files out, guard-tested):

- One JSON sidecar per disc archive in `data/exports/`, same basename as the per-disc `.7z`, carrying the full disc record including contents descriptions, so a single restored disc is self-describing without this website. Copy each sidecar next to its archive in private backup storage.
- `manifest.csv` and `manifest.json`: the whole collection in one table, including issue code source and described contents titles per disc.
- `cover-discs.dat`: a clrmamepro-style DAT with per-image size, CRC32, MD5, and SHA1 for all 63 image files, supplied by the 2026-12-31 scan. Unknown hashes are omitted, never fabricated.

```powershell
disc-catalog export-sidecars --catalog public\catalog.json --out-dir data\exports
```

The generated exports are committed (40 small JSON files) with a guard test that regenerates them byte-identically, so sidecars, DAT, manifest, and site cannot drift.

## Run the viewer

```powershell
npm ci
```

```powershell
npm run dev
```

Production build and preview:

```powershell
npm run build
```

```powershell
npm run preview
```

## Catalog schema (version 4)

Top level: `schema_version`, `source` (`collection` or `indexer`), `discs`,
and `warnings`. Each disc:

| Field | Meaning |
| --- | --- |
| `id` | Stable lowercase slug, used in `#/disc/<id>` links |
| `issue`, `title`, `date` | Hand metadata; date is `YYYY-MM` or `YYYY-MM-DD` |
| `status` | Hand metadata: `owned` or `missing` (empty placeholder) |
| `approx_size_mb` | Approximate size in MB from an archive listing; displayed with a tilde, superseded by exact `size_bytes` after a scan |
| `demos`, `extras`, `patches` | Hand-written content lists (two discs) |
| `derived_contents` | Demos/Extras/Patches derived from identified contents, with confidence, curated links, and coverage counts |
| `archive_url` | External download or collection link, https only |
| `notes` | Hand-written notes |
| `source_filename` | Primary image file name for this disc |
| `format`, `multi_image` | `iso` or `bin-cue`; true when a folder holds two discs |
| `issue_code`, `issue_code_source` | Volume/issue code and where it came from: `filename` where the image filename plainly encodes one, `archive-org` where it was derived from the matched Internet Archive item filename |
| `image_files` | Exact image inventory: `filename`, `size_bytes`, `crc32`, `sha256`, `md5`, `sha1`, `modified`, `accounting` (image bytes, file bytes on disc, padding, sector count and size; hashes beyond CRC32 arrive with a scan) |
| `archive_file` | Per-disc backup archive filename, matching the recompress script naming |
| `track_layout` | Cue sheet layout per cue file: track count, data/audio split, pregaps, index frames; null until scanned |
| `archive_org_status` | Internet Archive comparison result per disc and per image: `exact-match`, `different-rip`, `mixed` (two-image folders), `available` (missing discs), `not-found`, or `unknown`, with identifier, deep-link URL (validated against the identifier), their filename, size, and CRC32, an honest note, and checked date |
| `scan_errors` | Per-disc scan problems (malformed cue, unparseable tree), recorded instead of aborting the scan |
| `archive` | Per-disc backup archive record: `archive_bytes`, `ratio_pct`, `sha256`, `test_result` |
| `sha256`, `size_bytes`, `volume_label` | Exact size from the listing or a scan; hash and label from the indexer |
| `indexed` | Whether an ISO scan backs this entry |
| `duplicate_hash` | Present and true when another entry has the same hash |
| `files_indexed` | File entries listed inside the images by the scan, or null |
| `contents_summary` | Grouped contents at top-level granularity: totals (entries = files + folders, validated), category rows, and one row per top-level folder or root file with counts, bytes, category names, a confidence-labeled `description` from the hand mapping (or null), and `on_disc_text` quoted from an on-disc readme by the indexer (null until a rescan populates it) |
| `listing_file` | Lazy full listing path, `disc-files/<id>.json`, loaded on request; the catalog itself carries no raw file lists (`files` stays empty in the shipped catalog) |

Top level also carries `scan` (scan date, discs indexed, files listed, and the duplicate summary: shared contents, occurrences, method with the 64 MiB cap and hashed counts, most-widespread and largest examples; the full duplicate list stays in the scan output) and `scan_errors` for folders that failed outright.

## Tests and gates

```powershell
python -m ruff check --no-cache .
```

```powershell
python -m ruff format --check .
```

```powershell
python -m pytest -q
```

```powershell
npm test
```

```powershell
npm run typecheck
```

```powershell
npm run build
```

```powershell
npm run screenshots
```

CI runs the same gates in a validate job, builds in a second job, and
deploys to GitHub Pages in a third. See `docs/workflows.md`.

## Copyright note

This catalog is metadata and links: disc contents lists, file names,
sizes, and hashes, plus links to the Internet Archive and curated
title pages. No disc images or game files are hosted in this
repository or on the site, and title cards use generated monogram
tiles: no box art, game screenshots, or brand logos anywhere. Game,
magazine, and company names belong to their owners. The code is MIT
licensed; that license covers the code, not the cataloged works.
