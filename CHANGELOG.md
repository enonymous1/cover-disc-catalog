# Changelog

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
