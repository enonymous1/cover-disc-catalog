# Changelog

## 0.6.2 (2026-12-31)

- README refresh audited against v0.6.1 reality: CI and license
  badges added, repo link beside the live demo, detail screenshot
  caption corrected to the title-card view it shows, the stale
  hand-lists-only paragraph replaced with the derived-lists record
  (216 demos, 318 extras, 44 patches effective), proof numbers
  restated for this gate run, and the copyright note now states the
  no box art, screenshots, or brand logos rule. No UI or data
  change; version bump and cache-bust strings only.

## 0.6.1 (2026-12-31)

- Title cards: Demos, Extras, and Patches entries (derived and
  hand-entered alike) render as small cards with a generated
  monogram tile (title initials, deterministic color variant within
  the site palette), title header, kind icon and badge, likely
  label where applicable, and link source where linked. No box art,
  screenshots, brand logos, or hotlinked images. The whole card is
  the link when a curated URL exists; unlinked titles are plain
  non-interactive cards. Generic inline SVG icons by kind (demo,
  tool, video, patch, extra), drawn in site style.

## 0.6.0 (2026-12-31)

- Derived Demos, Extras, and Patches sections for every owned disc,
  from the content-description mapping kinds (demo/full game, other/
  video, patch; interface, redistributable, and docs excluded as
  disc plumbing). April 2001 and November 1996 keep their
  hand-entered lists as the authoritative record, never merged with
  derived items, with a note saying why; derivation there mostly
  duplicates the hand lists. Likely identifications stay labeled,
  unidentified entries are excluded but counted in a per-disc
  coverage note. Derived totals: 192 demos, 318 extras, 39 patches;
  effective totals with hand lists 216, 318, 44. Card chips and
  counts, list view, stats, content-type filter, and search all use
  the same effective lists, so a derived-only title (Brain Dead 13)
  is findable collection-wide.
- Curated title links: 93 of 121 confirmed mapping entries link to
  a verified page (86 MobyGames, 7 Wikipedia, 91 unique URLs,
  checked live 2026-12-31; MobyGames bot-blocks automated fetches,
  so verification was by page fetch, not status code alone). The 28
  unlinked confirmed entries are generic disc plumbing or ambiguous
  titles. Likely and unknown titles never carry a link, enforced by
  validation along with host-matches-source. Linked titles render
  with a dotted underline, arrow, and source name, open in a new
  tab, and the CSP still fetches nothing external. No CI link
  checker, deliberately: it would false-alarm on bot-blocking.
- Exports regenerated carrying derived lists and links in sidecars
  and derived counts in the manifest; the DAT changes only in its
  version header.

## 0.5.3 (2026-12-31)

- Ingestion scripts archived in `scripts/` for reference and
  reuse: `recompress-pc-gamer.ps1` byte-identical to the file run
  on 2026-12-30 (parameterized, `F:\xfer` defaults, deletes
  nothing, tests the original archive before extracting, skips
  existing outputs), `scan-pc-gamer.ps1` confirmed byte-identical
  to its delivered copy, and new `copy-sidecars-pc-gamer.ps1`,
  which copies the 40 per-disc JSON sidecars beside their
  matching `.7z` archives plus manifest and DAT into `_review`,
  hash-verifying every copy against the repo source and exiting
  nonzero on mismatch. Repo `data/exports/` stays canonical;
  beside-archive copies are generated and never hand-edited.
  All three scripts are ASCII-only and guard-tested.
- `docs/ingestion-history.md`: the pipeline in order (solid
  archive, per-disc recompress, exact inventory, archive.org CRC
  comparison, indexer scan, catalog and exports) with inputs,
  outputs, commands, measured results, and lessons, linked from
  the README provenance and scripts sections. No UI change;
  exports regenerated for the version stamp only.

## 0.5.2 (2026-12-31)

- Card spine consistency: the jewel-case spine now always shows the
  four-digit year. April 2001 showed its hand-entered issue 7.1 and
  November 1996 showed 2.10 while every neighbor showed a year, which
  read as a different kind of number down the chronological grid.
  The issue label moved into the card meta line (Issue 7.1, or the
  recorded issue code with its provenance: from image filename, or
  from Internet Archive match), and the list view row sub-line
  carries the same label; it previously showed no issue code at
  all. Detail header and fact grid wording unchanged. Guard tests
  assert every shipped disc spine matches the year pattern and that
  April 2001 meta carries Issue 7.1.

## 0.5.1 (2026-12-31)

- Content descriptions: hand-maintained mapping in
  `data/content-descriptions.json` (269 entries) identifies cryptic
  top-level folders with a display title, kind, confidence
  (confirmed, likely, unknown), and basis citing the evidence from
  scan listing paths, archive.org disc lists, or plainly encoded
  titles. Coverage: 868 of 1,597 rows confirmed or likely (54.3% of
  rows, 74.5% of contents bytes; confirmed 472 rows and 47.4% of
  bytes, likely 396 and 27.0%), 148 honest unknown demo folders by
  name pattern, 581 rows unidentified with on-disc name only.
  Likely and unknown stay labeled in the UI; search matches display
  titles collection-wide. The mapping is authoritative on rebuild,
  and sidecars and manifest carry the descriptions; the DAT changes
  only in its version header.
- Indexer: a future scan extracts on-disc description text (README,
  FILE_ID.DIZ, and kin at the top level or one folder deep, bounded
  size and length) into listing `description_text` and summary
  `on_disc_text`, synthetic-fixture tested. Current catalog text is
  null there until the owner rescans; hand descriptions win and are
  never overwritten by scan data.
- Detail polish: count labels reconcile (entries indexed means
  files plus folders, July 1995 2,569 = 2,471 + 98, guard-tested
  for every disc); the Internet Archive match is stated once with
  the checked date in the fact row, button and per-image lines
  kept; category chips are real filter buttons with pressed state;
  classification widened (game-data, library, config, InstallShield
  payloads) cutting other from 68.8% of files (37.3% of bytes) to
  19.9% (12.7%); top-level rows flow with the page behind a show-all
  toggle, no nested scroll box; the full listing filter appears
  only after the listing loads; issue codes derive from the matched
  archive.org item where the filename lacks one, labeled as such
  (July 1995 Disc 8; 21 discs derived, 22 filename-derived);
  chronological prev/next navigation beside All discs, missing
  placeholders included; fact grid tidied with a SHA-256 copy
  button and copied feedback.
- Grid/list toggle: compact sortable table view (date, title, size,
  format, archive ratio, entries indexed, archive.org status) of
  the same filtered discs as the card grid, sortable columns with
  aria-sort, unknown values last in both directions, missing discs
  honest in both views, preference remembered in localStorage.
  Phones drop columns into a title-cell subline so the table never
  horizontal-scrolls, measured on Pixel 7. The full file listing is
  a sortable table too (name, size, modified, category), folders
  labeled, render cap kept.
- Screenshot set grows to seven states (list desktop and mobile
  added, detail now July 1995 contents), manifest records layout
  measurements, axe zero and zero external requests in all states.

## 0.5.0 (2026-12-31)

- Full indexer scan folded in: all 40 owned discs indexed, 85,519
  file entries listed, volume labels, cue track layouts (May 1996
  and May 1998 confirmed multi-track with audio), sector/padding
  accounting, and CRC32/MD5/SHA1/SHA-256 on all 63 image files.
  Every scanned CRC32 and size cross-checked against the archive
  listing record; hand metadata and Internet Archive status
  preserved. The DAT now carries MD5 and SHA1 for every rom.
- Reconciliation fix: the raw scan reported 52 discs against 45
  known folders. Nine discs carry generic image names
  (`PC_GAMER.ISO`, `Image.iso`) and filename matching mismerged two
  scans and duplicated seven entries. All seven extras accounted
  for by name and cause; matching now leads with exact image
  identity (CRC32 plus size), then SHA-256, then folder title date,
  and a shared filename never decides. Regression test reproduces
  the generic-name case. Folded catalog stays 45 discs.
- Listing granularity, explicit and labeled: the catalog carries
  grouped contents summaries (category totals plus top-level rows)
  at 575 KB raw, about 46 KB gzipped; full per-file listings ship
  as 40 lazy `public/disc-files/<id>.json` files (22 MB raw) loaded
  from the detail page on request with in-browser filtering and a
  labeled render cap. Search covers top-level contents names.
- Duplicates summary: 4,525 shared file contents, 35,157
  occurrences, method and examples in the catalog and manifest;
  the full list stays in the scan output. Sidecars carry contents
  summaries; exports regenerated guard-tested byte-identical.
- Stats strip shows files listed; provenance records the scan.

## 0.4.1 (2026-12-31)

- Internet Archive status folded in from the 2026-12-31 CRC
  comparison: 29 of 42 images exact size and CRC32 matches, 13 same
  disc in a different rip, 0 not found, all 5 missing discs available
  there. Per-disc and per-image status with identifier, deep link,
  their filename, size, and CRC32, checked date, and honest notes
  (same-size different CRC proves difference, not superiority).
  Validator requires the URL to be the recorded identifier's details
  page. Detail pages show the status in plain words with per-image
  deep links, cards carry a small status badge, the stats strip adds
  the exact-match count, and sidecars and manifest carry the status
  through the export command. The DAT stays purely checksums.
- Scan fix from the first real run: the extracted archive nests disc
  folders under a wrapper folder (`extracted\PC Gamer\...`), which
  the indexer did not descend into, so it scanned zero folders and
  still exited clean. The indexer now searches up to three levels
  below the scan root for disc folders without double-counting, and
  an empty scan fails loudly with a nonzero exit naming the path and
  expected layout, writing no catalog. The PowerShell script
  preflights for disc images and fails if the scan indexes zero
  discs.

## 0.4.0 (2026-12-31)

- Indexer scan extracts preservation metadata in one pass per image:
  CRC32, MD5, SHA1, and SHA-256 hashes, cue sheet track layout (track
  count, data/audio split, pregaps, index frames), and sector/padding
  accounting (image bytes versus file bytes on disc). Malformed cue
  sheets and unparseable trees are recorded per disc in `scan_errors`
  instead of aborting the scan.
- Duplicate file detection across discs: same-size candidates are
  content-hashed up to a 64 MiB per-file cap, with the rule and the
  over-cap count recorded in the catalog. No completeness is claimed
  beyond the method.
- Schema version 4: `archive_file`, `track_layout`,
  `archive_org_status` (unknown until the archive.org CRC comparison
  is folded in), `scan_errors`, per-image `md5`/`sha1`/`accounting`,
  and top-level duplicate reporting. Merge fills blank per-image
  hashes by filename and never overwrites recorded values or exact
  archive records.
- One-command Windows scan script `scripts/scan-pc-gamer.ps1`:
  finds Python, verifies the repo, scans the extracted stash with
  progress, writes scan output, log, and summary to the review
  folder, deletes nothing, documented exit codes.
- Sidecar export (`disc-catalog export-sidecars`): one JSON sidecar
  per disc archive, collection manifest CSV and JSON, and a
  clrmamepro DAT, generated deterministically into `data/exports/`
  and guard-tested byte-identical. Unknown hashes are omitted from
  the DAT until a scan supplies them. Originals are never
  normalized; metadata travels with the backup instead.
- Viewer detail page shows track layout, Internet Archive match
  status, per-image SHA-256, and padding accounting when present,
  with honest not-indexed states when absent. Search covers volume
  labels.

## 0.3.1 (2026-12-31)

- Timeline bars now encode the data: height strictly proportional to
  disc count per year, with missing discs as a hollow hatched segment
  stacked on the solid owned segment, a legend, and year buttons whose
  accessible names state owned and missing counts. The old bars all
  rendered at one height because flex shrink collapsed them.
- Filter row aligned: the search label is one line ("Search", with the
  full descriptive accessible name on the input) and the placeholder
  fits untruncated at desktop width.
- Compact hero: tighter type and spacing, two-column filters on
  phones, so search and the first disc card start inside the first
  viewport on desktop and Pixel 7 (measured, not eyeballed).
- Favicon: disc mark in the site palette as SVG plus 32px PNG and
  180px apple-touch-icon fallbacks, versioned cache-bust queries.

## 0.3.0 (2026-12-30)

- Exact collection data from the owner archive listing export and
  per-disc recompress manifest: 40 owned discs with exact image
  filenames, sizes, CRC32 values, and timestamps (20 ISO, 20 BIN/CUE,
  two-disc folders in December 1997 and October 1998), plus per-disc
  archive sizes, ratios, SHA-256 hashes, and test results. Totals:
  26.15 GiB source to 19.88 GiB per-disc archives (76%), smaller than
  the original single solid archive.
- Schema version 3: `format`, `multi_image`, `issue_code`
  (filename-derived), `image_files`, and `archive` fields, validated
  fail-loud. Approximate sizes remain as history, exact sizes win.
- Indexer scans disc folders with ISO or BIN/CUE images, including
  multi-image folders, and parses raw BIN sectors (2352-byte Mode 1
  and Mode 2 Form 1) for the directory tree. Merge matches by hash,
  image filename, then folder title, and still fills blanks only.
- Viewer: exact stats, image file list with CRC32 on disc detail,
  format and archive facts, search by image filename and issue code.

## 0.2.1 (2026-12-30)

- App shell layout: header and a slim one-line footer are frozen edge
  to edge and only the main content scrolls, so the scrollbar never
  sits beside the navbar or footer. This fixes the reserved-gutter
  strip that ate into the navbar top right. The full provenance text
  moved to the end of the scrolling content, print styles restore
  normal flow, and a guard test encodes the shell contract.

## 0.2.0 (2026-12-30)

- Real collection catalog replaces the five-disc seed: 45 entries
  transcribed from the owner's `PC Gamer.7z` archive listing (40 discs
  owned, July 1995 to April 2001, plus 5 empty folders treated as
  missing placeholders). Contents are cataloged for November 1996 and
  April 2001 only; the rest honestly read as not cataloged yet.
- Schema version 2: new `status` (`owned` or `missing`) and
  `approx_size_mb` (approximate, labeled as such) hand fields. The
  indexer still fills blanks only, and an exact `size_bytes` from a
  scan upgrades an approximate size in the UI.
- Viewer: owned/missing status filter and badges, approximate size
  labels, owned/missing/approx-total stats, and a timeline that keeps
  the lone February 2005 placeholder out of the 1995 to 2001 run.

## 0.1.0 (2026-12-30)

Initial release.

- Python indexer (`disc-catalog` CLI, standard library only): ISO 9660
  and Joliet parsing, streaming SHA-256, heuristic file classification,
  progress output, hand-metadata merge that fills blanks only, schema
  validation with duplicate-hash flagging.
- React + TypeScript viewer: search, year and content-type filters,
  sorting, catalog stats, year timeline, hash-routed disc detail pages
  with grouped file listings, Light/Dark/Auto theme.
- Seed catalog of five PC Gamer demo discs transcribed from the
  Internet Archive collection page, clearly labeled in the UI.
- CI with separate validate, build, and deploy jobs; Dependabot
  grouped monthly for actions, npm, and pip.
- Screenshot set (desktop and mobile, light and dark, disc detail)
  with device manifest and axe checks.
