# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Taktbuch is a personal time-tracking app (time account, vacation, salary, reports) with two build targets from one source tree:

- **Offline** (`TARGET=offline`, default): a single self-contained `dist/taktbuch.html`, data in the browser's IndexedDB, no server. Distributed via GitHub releases.
- **Online** (`TARGET=online`): `dist/online/` (app + `login.html`, `konto.html`, `admin.html`, fonts, icons) served by the Fastify/PostgreSQL API in `packages/api`, shipped as a container image.

Code, comments, identifiers, commit messages and UI text are German. `CHANGELOG.md` is written in English.

## Commands

```bash
python3 build.py                          # offline build -> dist/taktbuch.html (also runs node --check on the bundled JS)
TARGET=online python3 build.py            # online build -> dist/online/
node tests/engine.test.js                 # core calculation tests (no framework, prints OK/FAIL)
python3 tests/ui.py dist/taktbuch.html    # Playwright UI smoke test of the offline build (also reports untranslated German in the EN UI)
python3 tests/upgrade.py old.html dist/taktbuch.html   # data saved by an old release must load/compute identically in the new one

# API (Node >= 22.18, runs .ts directly via type stripping, no compile step)
npm ci
npm run typecheck -w @taktbuch/api
TEST_DATABASE_URL=postgres://taktbuch:taktbuch@localhost:5432/taktbuch npm test -w @taktbuch/api
TEST_DATABASE_URL=... node --test --test-name-pattern="<name>" packages/api/test/api.test.ts   # single test
# Online end-to-end (needs TARGET=online build, Postgres, Playwright; starts the API itself and a local SMTP sink)
TEST_DATABASE_URL=... python3 tests/online.py
TEST_DATABASE_URL=... python3 tests/online_admin.py
```

Warning: the API tests and online e2e tests **drop and recreate schema `public`** in `TEST_DATABASE_URL`. Never point them at a real database. Without `TEST_DATABASE_URL` the API tests are skipped.

`pip install playwright && playwright install chromium` is required for the Python tests.

## Architecture

### Build (`build.py`)
No bundler, no third-party frontend libraries. `build.py` string-substitutes into `packages/web/template.html`:
- `//@@ENGINE@@` ← `packages/core/engine.js`
- `//@@APP@@` ← `window.__ZW_*` metadata (version, repo, target, help, what's-new) + `i18n-en.js` + `i18n.js` + the app files in fixed order `1-kern.js`, **storage adapter**, `2-ansichten.js`, `3-gehalt.js`, `4-aktionen.js`, `5-hilfe.js`.
- `<!--@@ICON@@-->` / `<!--@@MARK@@-->` ← brand SVGs (offline green "lokal", online blue "online").
- Online target replaces the Google Fonts links with self-hosted IBM Plex `@font-face` rules and disables the update check.

The app files are **not modules**: they are concatenated into one script and share global scope (`S` = app state, `R` = computed results, `recompute()`, `render()`, `save()`, `E` = engine, `DB` = storage adapter). Order matters.

`build.py` also regenerates `docs/HILFE.md` and `docs/HELP.md` from `packages/web/help.json` + `whatsnew.json`. Edit the JSON, not the Markdown.

### Layers
- `packages/core/engine.js`: pure calculation (time account, vacation and expiry, caps, breaks, German public holidays per state, payday). No DOM; UMD-style export (`window.StundenEngine` in the browser, `module.exports` in Node).
- `packages/web/app/`: UI state, views, salary, actions, help.
- `packages/web/storage/`: two interchangeable adapters exposing the same contract (`DB.get(k)` / `DB.set(k, v)`, async):
  - `indexeddb.js` (offline): one key-value store per profile. DB names and store must stay stable so existing user data is found.
  - `api.js` (online): local-first sync. State is split into records (`cfg:<key>`, `day:<date>`, `act:<id>`, `pay:<month>`), changes are queued in IndexedDB and pushed to `/api/sync`; Server-Sent Events (`/api/sync/events`) pull changes from other devices; last write per record wins.
- `packages/api/src/`: Fastify app assembled in `server.ts` from route modules (`auth`, `account`, `admin`, `kv`, `sync`, `web`, `status`). Config only via environment variables (`config.ts`; required: `DATABASE_URL`, `PUBLIC_ORIGIN`, `TOTP_KEY`). Auth is invite-only with password (argon2) + mandatory TOTP + recovery codes. Admin actions require a fresh second-factor check. Writing `/api/*` requests must carry `Origin == PUBLIC_ORIGIN` (CSRF).
- Multi-tenancy: user data tables (`kv`, `records`) use PostgreSQL row-level security keyed on `app.org_id`; access them inside `withOrg(db, orgId, fn)` from `db.ts`.
- Migrations: numbered `packages/api/src/migrations/NNN_*.sql`, applied in filename order on startup (advisory-locked). Add a new file; never edit an applied one.
- `web.ts` serves the built pages with a strict CSP that whitelists the inline scripts **by SHA-256 hash**, computed from the built files at runtime.
- `cli.ts`: operator commands (`migrate`, `invite`, `admin`, `change-email`).

### i18n
The UI is written in German. English comes from a translation layer that rewrites rendered DOM text using `packages/web/i18n-en.js`: key = German text with numbers replaced by `#` (weekday `<WD>`, month `<MON>`), value = English text. **Every new or changed German UI string needs a matching entry there**, otherwise it stays German in the English UI (`tests/ui.py` reports leftovers).

### Compatibility
Users replace the offline HTML file in place and keep their IndexedDB data. Changes to the stored state shape need migration on load, and must pass `tests/upgrade.py` (CI runs it against the last release from the `dist` branch).

## Releasing

1. Bump `VERSION`, add `## x.y.z` to `CHANGELOG.md` (the release notes are extracted from it) and an entry in `packages/web/whatsnew.json` (both `de` and `en`; shown in the app after an update).
2. Run the **Release** workflow or push tag `vX.Y.Z` (must match `VERSION`). It builds, creates the GitHub release with `taktbuch.html` and force-pushes the build to the `dist` branch (used by the in-app installer and the CI upgrade test).

Recent history shows feature branches merged via PRs, with commit subjects like `1.13.1: <German summary>`. CI (`.github/workflows/ci.yml`) runs the offline build/tests/upgrade test and the API typecheck/tests/online e2e against Postgres 16. `image.yml` builds the container (pushed to GHCR from `main` and tags).
