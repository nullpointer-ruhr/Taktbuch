# Taktbuch

*Formerly called Zeitwerk.*

**English** | [Deutsch](README.de.md)

A personal time account: time tracking, activities, reports, salary and vacation planning. Taktbuch comes in two versions:

- **Local** (`taktbuch.html`): a single file that runs entirely in your browser. There is no server and no login, your data is stored in the browser's IndexedDB.
- **Taktbuch Online**: the same app on a server, with sign-in (password and authenticator app) and your data on all your devices. Accounts are by invitation only.

The app is available in English and German.

## Use the local version

1. Download `taktbuch.html` from the [latest release](../../releases/latest).
2. Open it by double-click in a browser (Chrome or Edge). The local file is enough, no web access is needed.
3. On first start choose a template (with or without vacation expiry and time-balance cap). Every rule can be changed individually later under **Settings**.
4. Optional: import an existing hours Excel file under **Settings** (section **Data**).

Always open the file in the same browser, otherwise your data is not there. Under **Settings → Data** you can save a JSON backup (also to move to another device).

## Use Taktbuch Online

- **Invitation:** you get a link by e-mail and create your account with e-mail address and password (at least 12 characters).
- **Second factor:** at the first sign-in you set up an authenticator app (e.g. Microsoft Authenticator or Aegis) and get ten recovery codes. Each code works once and replaces the app code if your phone is not at hand. Every sign-in needs password and code.
- **Forgot password:** a link by e-mail, plus the code from the app or a recovery code.
- **Account page:** change password and e-mail address, renew recovery codes, see and sign out devices, export your data, delete the account.
- **Install as an app:** in Chrome and Edge (desktop and Android) with the "Install" button in the header, on iPhone and iPad in Safari via Share → "Add to Home Screen". The app then has its own icon and window and also starts without network.
- **Sync:** a dot at the top shows whether everything is on the server. Without a connection you keep working; changes are kept in the browser and sent later. If two devices change the same entry, the change sent last wins.

### Data and security (Online)

- Your data is stored in a PostgreSQL database on the operator's server. Each account's data is kept apart by the database itself (row-level security), in addition to the checks in the application.
- Passwords are stored as Argon2id hashes. The second factor (TOTP) is mandatory, the TOTP secret is stored encrypted (AES-256-GCM). Sign-in links, sessions and recovery codes are only stored as hashes.
- The browser keeps a local copy (IndexedDB) for working offline, and a service worker keeps the app page, fonts and icons (never API responses). **Signing out** deletes both.
- The export on the account page uses the format of the app backup and can be restored in the local version.

### Switching between local and online

Save a backup in one version (**Settings → Data**, online also on the account page) and restore it in the other under **Settings → Data**.

## Settings

All rules (target hours, breaks, vacation, time account, public holidays per state) are under **Settings**. Under **General** you also choose the appearance (light, dark, automatic) and one of eight accent colors.

## Language

Switch between English and German with **DE / EN** in the top right. On first start the browser language is preselected. More languages are planned (issue #28). In Taktbuch Online, the sign-in, account and admin pages are currently German only.

## Updates

**Local version:** the app asks GitHub for the latest release at most once a day. Only the version number is requested, no data is sent. When a newer version exists, a banner appears at the top with a download button. Download the new file, save a backup under **Data**, then open the new file instead of the old one. Your data stays in the browser. If GitHub is not reachable, nothing happens.

**Online:** no update check, the server always delivers the current version. An open app shows "Reload" when a new version is available.

## Develop

```bash
python3 build.py                          # local version: dist/taktbuch.html
TARGET=online python3 build.py            # online UI: dist/online/
node tests/engine.test.js                 # calculation logic
pip install playwright && playwright install chromium
python3 tests/ui.py dist/taktbuch.html    # UI smoke test, incl. English UI
```

Layout:

- `packages/core/engine.js`: pure calculation logic, no DOM
- `packages/web/app/`: state, views, salary, actions; `packages/web/template.html`: markup and CSS
- `packages/web/storage/`: storage adapter, `indexeddb.js` (local) or `api.js` (online: local copy, sync with the server, live updates)
- `packages/web/online/`: sign-in, account and admin pages
- `packages/web/i18n.js` and `packages/web/i18n-en.js`: language switch and English dictionary
- `packages/web/help.json`, `packages/web/whatsnew.json`: help and "What's new" (`build.py` also writes `docs/HELP.md` and `docs/HILFE.md`)
- `packages/web/fonts/`: IBM Plex fonts for the online version
- `packages/api/`: server for Taktbuch Online (Node.js, Fastify, PostgreSQL)

The build bundles the UI into one file without third-party libraries.

The app is written in German (including code comments). The English text comes from the dictionary in `packages/web/i18n-en.js`: key = German text with numbers as `#`, value = English text. A new German text needs an entry there, otherwise it stays German in the English UI. The UI test reports leftover German.

### Server (Taktbuch Online)

Needs Node.js 22.18 or newer (the container image uses Node 24) and PostgreSQL.

```bash
npm ci
npm run typecheck -w @taktbuch/api
TARGET=online python3 build.py
DATABASE_URL=postgres://... PUBLIC_ORIGIN=http://localhost:8080 TOTP_KEY="$(openssl rand -base64 32)" npm start -w @taktbuch/api
```

The server applies database migrations on start. Configuration is done with environment variables only:

| Variable | |
|---|---|
| `DATABASE_URL` | PostgreSQL connection (required) |
| `PUBLIC_ORIGIN` | public address, e.g. `https://taktbuch.example` (required) |
| `TOTP_KEY` | 32 bytes, Base64, encrypts the TOTP secrets (required, keep it: without it no one can sign in) |
| `PORT`, `HOST` | default `8080`, `0.0.0.0` |
| `SECURE_COOKIES` | default `true` if `PUBLIC_ORIGIN` starts with `https://` |
| `TRUST_PROXY` | default `true` (behind a reverse proxy); set `false` without one |
| `SESSION_DAYS` | default `30` |
| `SELF_SIGNUP` | `true`: anyone can create an account on the sign-in page (link by mail, needs SMTP); default `false`, invitations only |
| `SIGNUP_DAILY_MAX` | at most this many sign-up mails per 24 hours, default `50` |
| `DEMO` | `true`: live demo without an account at `/demo` (also "Ohne Konto ausprobieren" on the sign-in page). Each visitor gets an own sandbox with sample data; all demo accounts are deleted at 00:00 Europe/Berlin (or now with `cli.ts demo-reset`); default `false` |
| `DEMO_DAILY_MAX` | at most this many new demo sandboxes per day, default `500` |
| `SMTP_URL` or `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | mail delivery; without it no mails (invitation links are shown instead, "Forgot password" is off) |
| `MAIL_FROM`, `MAIL_REPLY_TO` | sender and reply address |

Command line (same environment): `node packages/api/src/cli.ts migrate`, `invite [e-mail] [--days=N]`, `admin <e-mail>` (invitation for an admin account), `change-email <old> <new>`.

Container image: `docker build -t taktbuch .` (CI publishes it to GHCR).

Tests against a PostgreSQL database. **They empty the database** (schema `public` is recreated), so use a separate test database:

```bash
TEST_DATABASE_URL=postgres://... npm test -w @taktbuch/api
TEST_DATABASE_URL=postgres://... python3 tests/online.py         # needs TARGET=online build
TEST_DATABASE_URL=postgres://... python3 tests/online_admin.py
TEST_DATABASE_URL=postgres://... python3 tests/online_pwa.py        # installable app, start without network, update
```

Operating details (servers, deployment) are not part of this repository.

### Fonts

The app uses IBM Plex (SIL Open Font License, see `packages/web/fonts/OFL.txt`). The local version loads it from Google Fonts and falls back to system fonts without web access. The online version serves the font files from its own server, no request goes to Google.

### Publish a new version

1. Bump `VERSION`, add a section `## x.y.z` to `CHANGELOG.md` and an entry in `packages/web/whatsnew.json` (shown in the app after an update), commit and push.
2. Run the **Release** workflow (GitHub: Actions, Release, Run workflow), or push a tag `vX.Y.Z`.
3. The workflow builds the file, creates the tag and the release with `taktbuch.html`. The release text comes from the changelog and shows in the app under “What’s new?”.

The update check uses the repository from `REPO.txt` (in release builds automatically the current repository).

## License

MIT, see [LICENSE](LICENSE).

Help: [docs/HELP.md](docs/HELP.md)
