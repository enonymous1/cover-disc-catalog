# Changelog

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
