# Workflows and actions

One workflow, three jobs. Validate, build, and deploy are separate jobs
on purpose: a deploy can be re-run on its own without rebuilding, and a
failed validation never reaches the build.

## `.github/workflows/pages.yml` (CI and Pages)

Triggers: push to `main`, pull requests, manual dispatch. The deploy job
only runs on `main`.

| Job | What it does |
| --- | --- |
| `validate` | Disc-image guard (`git ls-files` must contain no ISO or archive files), Ruff lint and format check, pytest, catalog validation, Vitest, TypeScript typecheck |
| `build` | `npm ci`, `npm run build`, uploads `dist/` as the Pages artifact |
| `deploy` | Publishes the artifact to GitHub Pages (main only) |

## Actions used

All actions are first-party GitHub actions.

| Action | Vendor | Link | Typical usage here |
| --- | --- | --- | --- |
| `actions/checkout@v7` | GitHub | https://github.com/actions/checkout | Check out the repo in validate and build jobs |
| `actions/setup-python@v7` | GitHub | https://github.com/actions/setup-python | Python 3.12 for the indexer gate |
| `actions/setup-node@v7` | GitHub | https://github.com/actions/setup-node | Node 24 with npm cache for tests and build |
| `actions/configure-pages@v6` | GitHub | https://github.com/actions/configure-pages | Configure the Pages deployment in the build job |
| `actions/upload-pages-artifact@v5` | GitHub | https://github.com/actions/upload-pages-artifact | Upload `dist/` as the Pages artifact |
| `actions/deploy-pages@v5` | GitHub | https://github.com/actions/deploy-pages | Deploy the artifact, in its own job with `pages: write` and `id-token: write` |

## Dependabot

`.github/dependabot.yml` groups updates monthly per ecosystem
(github-actions, npm, pip) so bumps arrive as one reviewable PR each.
The Pages upload and deploy actions are coupled and should move
together when Dependabot proposes them.
