# Changelog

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
