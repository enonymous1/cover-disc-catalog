# AGENTS.md

Cover Disc Catalog: a Python ISO 9660 indexer plus a static Vite +
React + TypeScript viewer for magazine cover discs. Metadata and
archive links only; disc images are never hosted or committed.

## Commands

- Install Python: `python -m pip install -e ".[dev]"` (Python 3.12+)
- Install web: `npm ci` (Node >= 20.19)
- Index disc folders or images: `disc-catalog scan <disc-dir> --metadata data/discs.json --out public/catalog.json` (full listings go to `public/disc-files/`, catalog carries grouped summaries)
- Scan matching leads with exact image identity (CRC32 plus size); a filename shared by several discs never decides a match (generic names caused the 52-from-45 mismerge)
- Rebuild collection catalog: `disc-catalog build --metadata data/discs.json --out public/catalog.json`
- Regenerate sidecars/manifest/DAT after catalog changes: `disc-catalog export-sidecars` (writes `data/exports/`, guard-tested byte-identical)
- Windows scan of the extracted stash: `scripts/scan-pc-gamer.ps1` (ASCII-only, PowerShell 5.1)
- Dev: `npm run dev` · Preview build: `npm run preview`
- Python gate: `python -m ruff check --no-cache .`, `python -m ruff format --check .`, `python -m pytest -q`
- Web gate: `npm test`, `npm run typecheck`, `npm run build`
- Screenshots: `npm run screenshots` (needs a build first; manifest in `screenshots/`)

Done means: Ruff, pytest, Vitest, typecheck, and build all pass and
are reported with real numbers. Never claim a gate passed without
running it.

## Boundaries

Always:
- Hand metadata in `data/discs.json` is never overwritten by a scan.
  The indexer fills blanks only; the merge test guards this.
- Content descriptions live in `data/content-descriptions.json`
  (hand-maintained, confidence labeled, basis cited). The mapping is
  authoritative on rebuild; scan-extracted on-disc readme text fills
  its own field and never overwrites a hand description. Unidentified
  folders get no entry, never an invented title.
- `public/catalog.json` is generated. Regenerate it with the indexer
  or the build command; do not hand-edit it.
- Catalog data stays honest: approximate sizes are labeled approximate
  (`approx_size_mb`), never presented as exact; exact image data
  (`image_files`, `archive`) comes from the listing, manifest, or a
  scan. No invented hashes,
  file listings, contents, or per-disc archive URLs. Unknown fields
  stay null, and empty contents lists mean not cataloged yet.
- External links open in a new tab with `rel="noopener noreferrer"`;
  a guard test counts them.
- Theme stored value is the mode (light, dark, auto), never the
  resolved theme. Keep `public/theme-init.js` in sync with
  `src/lib/theme.ts`.
- Screenshots come from Playwright device descriptors with a fresh
  context per shot, and the manifest is updated in the same change.

Ask first:
- Adding a dependency, a backend, a database, or any upload path.
- Changing the catalog schema version or the data contract fields.
- Hosting any disc content beyond metadata and external links.

Never:
- Commit a disc image or archive (`*.iso`, `*.bin`, `*.cue`, `*.7z`
  and friends are gitignored; CI also fails on tracked ones).
- Edit `dist/` or `node_modules/`; both are generated.
- Weaken the merge, schema, axe, manifest, or em dash guards to go
  green.
- Commit secrets or `.env` files.

## Further context

- `README.md`: architecture, schema, and run instructions; keep it
  truthful when behavior changes.
- `docs/workflows.md`: workflow and action vendors; read before
  touching CI or Pages.
- `.github/workflows/`: validate, build, and deploy are separate
  jobs; keep them split.
