# Cover Disc Catalog

A searchable catalog of magazine cover discs: what demos, extras, and
patches were on each disc, plus the full file listing once a disc image
has been indexed. Downloads live on the Internet Archive. This project
hosts metadata and links only, never disc images.

**Live demo:** https://enonymous1.github.io/cover-disc-catalog/
(live once the repo is pushed and GitHub Pages is enabled with the
GitHub Actions source)

**Stack, in job-post words:** Python 3.12 data pipeline and CLI,
ISO 9660 parsing, schema validation, TypeScript, React 19, Vite,
static site generation for GitHub Pages, Vitest and pytest test
suites, GitHub Actions CI/CD, accessibility checked with axe.

## Screenshots

Desktop, light and dark, seed catalog loaded:

<p>
  <a href="screenshots/desktop-light.png"><img src="screenshots/desktop-light.png" alt="Cover Disc Catalog home page, desktop, light theme" width="49%"></a>
  <a href="screenshots/desktop-dark.png"><img src="screenshots/desktop-dark.png" alt="Cover Disc Catalog home page, desktop, dark theme" width="49%"></a>
</p>

Mobile (Pixel 7 device descriptor), light and dark:

<p>
  <a href="screenshots/mobile-light.png"><img src="screenshots/mobile-light.png" alt="Cover Disc Catalog home page, mobile, light theme" width="32%"></a>
  <a href="screenshots/mobile-dark.png"><img src="screenshots/mobile-dark.png" alt="Cover Disc Catalog home page, mobile, dark theme" width="32%"></a>
</p>

Disc detail view, dark:

<p>
  <a href="screenshots/detail-desktop-dark.png"><img src="screenshots/detail-desktop-dark.png" alt="Disc detail page for PC Gamer Demo Disc 7.1, desktop, dark theme" width="80%"></a>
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
  both-endian fields. Computes a streaming SHA-256 per image, classifies
  files heuristically by extension and path (installer, patch, video,
  audio, docs, archive, image, executable, other), and prints progress
  as it scans. Rock Ridge names are not parsed; discs that only carry
  Rock Ridge fall back to plain ISO 9660 names.
- **Hand metadata is never overwritten.** `data/discs.json` holds the
  human facts (issue, date, demos, extras, patches, archive link,
  notes). The indexer matches scans to hand records by SHA-256, then by
  filename, and fills blanks only. Re-running a scan preserves every
  hand-typed field exactly. This is tested, not just intended.
- **One data contract.** The indexer emits `public/catalog.json`
  (schema_version 1, deterministic sorted output, validated before it
  is written: bad dates and duplicate ids fail loud, duplicate hashes
  are flagged as warnings and kept as separate entries). The viewer
  reads only that file.
- **Static React viewer** (Vite, TypeScript strict, plain CSS, no
  router or state library). Search across titles, demos, extras,
  patches, and file paths; filter by year and content type; sort by
  date or title; a year timeline built from the catalog data; hash
  routes (`#/disc/<id>`) so disc links are shareable on GitHub Pages.
  Light, Dark, and Auto themes follow the operating system live in
  Auto, with the stored value being the mode.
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

Numbers from the gate run that produced v0.1.0, not aspirations:

- Python: Ruff lint and format check clean, 25 pytest tests passing,
  including a synthetic ISO 9660 fixture built in-test (no binary
  fixtures, no real disc images in the repo), merge-preservation,
  duplicate-hash, and schema validation tests.
- Web: TypeScript strict typecheck clean, 15 Vitest tests passing
  (search, filter, sort, stats, theme logic, external-link and
  screenshot-manifest guards), Vite production build with
  content-hashed JS and CSS assets.
- Accessibility: axe (WCAG 2.0/2.1 A and AA) reports zero violations
  across the five screenshot states, and the capture script fails if
  any request leaves localhost.
- Seed catalog: 5 discs, 68 demos, 0 files indexed. The zeros are
  honest: seed discs carry no invented sizes, hashes, or file listings.

## Seed data honesty note

The shipped catalog is a seed dataset: five PC Gamer demo discs
(2.10, 2.12, 7.1, 7.3, 7.5) with contents transcribed from the
Internet Archive collection page,
https://archive.org/details/pc-gamer-demo-disc-collection
Each disc links to that collection because individual item URLs were
not verified. Running the indexer over real ISO files replaces the
seed with a full catalog, and the UI footer says which one it is
showing.

## Run the indexer

Windows, PowerShell, one line at a time from the repo root:

```powershell
py -m pip install -e ".[dev]"
```

```powershell
disc-catalog scan "D:\ISOs" --metadata data\discs.json --out public\catalog.json
```

The scan prints each ISO as it hashes and parses it. To rebuild the
seed catalog from hand metadata only:

```powershell
disc-catalog build --metadata data\discs.json --out public\catalog.json
```

To check an existing catalog against the schema:

```powershell
disc-catalog validate public\catalog.json
```

Matching rules, in order: a hand record with a `sha256` matches the
scan with that hash; otherwise `source_filename` matches the ISO file
name. Hand discs with no scan stay in the catalog as not indexed yet.
Scanned discs with no hand record are added with their volume label as
the title, ready for hand metadata to be written for them.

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

## Catalog schema (version 1)

Top level: `schema_version`, `source` (`seed` or `indexer`), `discs`,
and `warnings`. Each disc:

| Field | Meaning |
| --- | --- |
| `id` | Stable lowercase slug, used in `#/disc/<id>` links |
| `issue`, `title`, `date` | Hand metadata; date is `YYYY-MM` or `YYYY-MM-DD` |
| `demos`, `extras`, `patches` | Hand-written content lists |
| `archive_url` | External download or collection link, https only |
| `notes` | Hand-written notes |
| `source_filename` | ISO file name this disc was scanned from |
| `sha256`, `size_bytes`, `volume_label` | From the indexer; null until scanned |
| `indexed` | Whether an ISO scan backs this entry |
| `duplicate_hash` | Present and true when another entry has the same hash |
| `files` | Indexed file listing: `path`, `size_bytes`, `modified`, `category` (heuristic), `is_directory` |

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
sizes, and hashes, plus links to the Internet Archive. No disc images
or game files are hosted in this repository or on the site. Game,
magazine, and company names belong to their owners. The code is MIT
licensed; that license covers the code, not the cataloged works.
