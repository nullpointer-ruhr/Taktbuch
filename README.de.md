# Taktbuch

*Früher: Zeitwerk.*

[English](README.md) | **Deutsch**

Persönliches Stundenkonto: Zeiterfassung, Tätigkeiten, Auswertung, Gehalt und Urlaubsplanung. Taktbuch gibt es in zwei Varianten:

- **Lokal** (`taktbuch.html`): eine einzelne Datei, die komplett im Browser läuft. Es gibt keinen Server und keine Anmeldung, die Daten liegen in IndexedDB deines Browsers.
- **Taktbuch Online**: dieselbe App auf einem Server, mit Anmeldung (Passwort und Authenticator-App) und deinen Daten auf allen Geräten. Konten gibt es nur auf Einladung.

Die App gibt es auf Deutsch und Englisch.

## Lokale Version benutzen

1. Auf der Seite [Releases](../../releases/latest) die Datei `taktbuch.html` herunterladen.
2. Per Doppelklick im Browser öffnen (Chrome oder Edge). Auf dem Firmenrechner reicht die lokale Datei, es ist kein Zugriff auf Webseiten nötig.
3. Beim ersten Start eine Vorlage wählen (mit oder ohne Urlaubsverfall und Kappung). Alle Regeln lassen sich unter **Einstellungen** einzeln ändern.
4. Optional: unter **Einstellungen → Daten** eine bestehende Stunden-Excel importieren.

Wichtig: Immer im selben Browser und mit demselben Profil öffnen, sonst sind die Daten nicht da. Unter **Einstellungen → Daten** gibt es eine Sicherung als JSON (auch zum Umzug auf ein anderes Gerät).

## Taktbuch Online benutzen

- **Einladung:** Du bekommst einen Link per Mail und legst dein Konto mit E-Mail-Adresse und Passwort an (mindestens 12 Zeichen).
- **Zweiter Faktor:** Beim ersten Anmelden richtest du eine Authenticator-App ein (z. B. Microsoft Authenticator oder Aegis) und bekommst zehn Recovery-Codes. Jeder Code funktioniert einmal und ersetzt den Code aus der App, wenn das Handy fehlt. Jede Anmeldung braucht Passwort und Code.
- **Passwort vergessen:** Link per Mail, dazu der Code aus der App oder ein Recovery-Code.
- **Konto-Seite:** Passwort und E-Mail-Adresse ändern, Recovery-Codes erneuern, Geräte sehen und abmelden, Daten exportieren, Konto löschen.
- **Als App installieren:** in Chrome und Edge (PC und Android) über den Knopf „Installieren“ oben, auf iPhone und iPad in Safari über Teilen → „Zum Home-Bildschirm“. Die App hat dann ein eigenes Symbol und Fenster und startet auch ohne Netz.
- **Synchronisation:** Ein Punkt oben zeigt, ob alles auf dem Server ist. Ohne Verbindung arbeitest du weiter; Änderungen bleiben im Browser und werden später übertragen. Ändern zwei Geräte denselben Eintrag, gilt die zuletzt übertragene Änderung.

### Daten und Sicherheit (Online)

- Die Daten liegen in einer PostgreSQL-Datenbank auf dem Server des Betreibers. Die Daten der Konten trennt die Datenbank selbst (Row-Level-Security), zusätzlich zu den Prüfungen in der Anwendung.
- Passwörter werden als Argon2id-Hash gespeichert. Der zweite Faktor (TOTP) ist Pflicht, das TOTP-Secret liegt verschlüsselt (AES-256-GCM). Anmelde-Links, Sessions und Recovery-Codes werden nur als Hash gespeichert.
- Der Browser hält eine lokale Kopie (IndexedDB), damit du auch ohne Verbindung arbeiten kannst, und ein Service Worker speichert App-Seite, Schriften und Symbole (nie Antworten der API). **Abmelden** löscht beides.
- Der Export auf der Konto-Seite hat das Format der App-Sicherung und lässt sich in der lokalen Version einlesen.

### Wechsel zwischen lokal und online

In der einen Version eine Sicherung speichern (**Einstellungen → Daten**, online auch auf der Konto-Seite) und in der anderen unter **Einstellungen → Daten** einlesen.

## Einstellungen

Alle Regeln (Sollstunden, Pausen, Urlaub, Zeitkonto, Feiertage nach Bundesland) stehen unter **Einstellungen**. Unter **Allgemein** wählst du außerdem die Darstellung (hell, dunkel, automatisch) und eine von acht Akzentfarben.

## Sprache

Umschalten zwischen Deutsch und Englisch mit **DE / EN** oben rechts. Beim ersten Start wird die Browsersprache vorgewählt. Weitere Sprachen sind geplant (Issue #28). In Taktbuch Online sind Anmelde-, Konto- und Verwaltungsseite bisher nur auf Deutsch.

## Updates

**Lokale Version:** Die App fragt höchstens einmal am Tag bei GitHub nach der neuesten Version. Dabei geht nur die Versionsnummer raus, keine Daten. Gibt es eine neue Version, erscheint oben ein Hinweis mit Download-Button. Neue Datei laden, vorher unter **Daten** eine Sicherung speichern, dann die neue Datei statt der alten öffnen. Die Daten bleiben im Browser erhalten. Ist GitHub nicht erreichbar, passiert nichts.

**Online:** keine Update-Prüfung, der Server liefert immer die aktuelle Version. Eine geöffnete App zeigt „Neu laden“, wenn es eine neue Version gibt.

## Entwickeln

```bash
python3 build.py                          # lokale Version: dist/taktbuch.html
TARGET=online python3 build.py            # Online-Oberfläche: dist/online/
node tests/engine.test.js                 # Rechenlogik
pip install playwright && playwright install chromium
python3 tests/ui.py dist/taktbuch.html    # UI-Smoketest, auch englische Oberfläche
```

Aufbau:

- `packages/core/engine.js`: reine Rechenlogik, kein DOM
- `packages/web/app/`: Zustand, Ansichten, Gehalt, Aktionen; `packages/web/template.html`: Gerüst und CSS
- `packages/web/storage/`: Speicher-Adapter, `indexeddb.js` (lokal) oder `api.js` (online: lokale Kopie, Abgleich mit dem Server, Live-Aktualisierung)
- `packages/web/online/`: Anmelde-, Konto- und Verwaltungsseite
- `packages/web/i18n.js` und `packages/web/i18n-en.js`: Sprachumschaltung und englisches Wörterbuch
- `packages/web/help.json`, `packages/web/whatsnew.json`: Hilfe und „Was ist neu“ (`build.py` schreibt daraus auch `docs/HILFE.md` und `docs/HELP.md`)
- `packages/web/fonts/`: Schriften IBM Plex für die Online-Version
- `packages/api/`: Server für Taktbuch Online (Node.js, Fastify, PostgreSQL)

Der Build setzt die Oberfläche zu einer Datei ohne Fremdbibliotheken zusammen.

Die App ist auf Deutsch geschrieben (auch die Kommentare im Code), der englische Text kommt aus dem Wörterbuch `packages/web/i18n-en.js`: Schlüssel = deutscher Text mit Zahlen als `#`, Wert = englischer Text. Neue deutsche Texte brauchen dort einen Eintrag, sonst bleiben sie in der englischen Oberfläche deutsch. Der UI-Test meldet deutsche Reste.

### Server (Taktbuch Online)

Braucht Node.js 22.18 oder neuer (das Container-Image nutzt Node 24) und PostgreSQL.

```bash
npm ci
npm run typecheck -w @taktbuch/api
TARGET=online python3 build.py
DATABASE_URL=postgres://... PUBLIC_ORIGIN=http://localhost:8080 TOTP_KEY="$(openssl rand -base64 32)" npm start -w @taktbuch/api
```

Der Server spielt beim Start die Datenbank-Migrationen ein. Konfiguriert wird nur über Umgebungsvariablen:

| Variable | |
|---|---|
| `DATABASE_URL` | Verbindung zu PostgreSQL (Pflicht) |
| `PUBLIC_ORIGIN` | öffentliche Adresse, z. B. `https://taktbuch.example` (Pflicht) |
| `TOTP_KEY` | 32 Byte, Base64, verschlüsselt die TOTP-Secrets (Pflicht; gut aufbewahren, ohne ihn kann sich niemand mehr anmelden) |
| `PORT`, `HOST` | Standard `8080`, `0.0.0.0` |
| `SECURE_COOKIES` | Standard `true`, wenn `PUBLIC_ORIGIN` mit `https://` beginnt |
| `TRUST_PROXY` | Standard `true` (hinter einem Reverse-Proxy); ohne Proxy auf `false` setzen |
| `SESSION_DAYS` | Standard `30` |
| `SELF_SIGNUP` | `true`: Konto selbst anlegen auf der Anmeldeseite (Link per Mail, braucht SMTP); Standard `false`, nur Einladungen |
| `SIGNUP_DAILY_MAX` | höchstens so viele Registrierungs-Mails in 24 Stunden, Standard `50` |
| `DEMO` | `true`: Live-Demo ohne Konto unter `/demo` (auch „Ohne Konto ausprobieren“ auf der Anmeldeseite). Jeder Besucher bekommt eine eigene Spielwiese mit Beispieldaten; alle Demo-Zugänge werden um 00:00 Uhr (Europe/Berlin) gelöscht (sofort mit `cli.ts demo-reset`); Standard `false` |
| `DEMO_DAILY_MAX` | höchstens so viele neue Demo-Zugänge pro Tag, Standard `500` |
| `SMTP_URL` oder `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | Mailversand; ohne ihn keine Mails (Einladungslinks werden stattdessen angezeigt, „Passwort vergessen“ ist aus) |
| `MAIL_FROM`, `MAIL_REPLY_TO` | Absender und Antwortadresse |

Kommandozeile (gleiche Umgebung): `node packages/api/src/cli.ts migrate`, `invite [E-Mail] [--days=N]`, `admin <E-Mail>` (Einladung für ein Admin-Konto), `change-email <alt> <neu>`.

Container-Image: `docker build -t taktbuch .` (die CI veröffentlicht es auf GHCR).

Tests gegen eine PostgreSQL-Datenbank. **Sie leeren die Datenbank** (Schema `public` wird neu angelegt), deshalb eine eigene Testdatenbank verwenden:

```bash
TEST_DATABASE_URL=postgres://... npm test -w @taktbuch/api
TEST_DATABASE_URL=postgres://... python3 tests/online.py         # braucht den Build TARGET=online
TEST_DATABASE_URL=postgres://... python3 tests/online_admin.py
TEST_DATABASE_URL=postgres://... python3 tests/online_pwa.py        # installierbare App, Start ohne Netz, Update
```

Details zum Betrieb (Server, Ausrollen) gehören nicht in dieses Repository.

### Schriften

Die App nutzt IBM Plex (SIL Open Font License, siehe `packages/web/fonts/OFL.txt`). Die lokale Version lädt die Schriften von Google Fonts und nimmt ohne Webzugriff die Systemschriften. Die Online-Version liefert die Schriftdateien vom eigenen Server aus, es geht keine Anfrage an Google.

### Neue Version veröffentlichen

1. `VERSION` hochzählen, `CHANGELOG.md` ergänzen (Abschnitt `## x.y.z`) und `packages/web/whatsnew.json` (Anzeige „Was ist neu“ nach dem Update), committen und pushen.
2. Den Workflow **Release** starten (GitHub: Actions, Release, Run workflow) oder einen Tag `vX.Y.Z` pushen.
3. Der Workflow baut die Datei, prüft Tag gegen `VERSION` und legt Tag und Release mit `taktbuch.html` an. Der Text kommt aus dem Changelog und erscheint in der App unter „Was ist neu?“.

Die Update-Prüfung nutzt das Repo aus `REPO.txt` (im Release-Build automatisch das aktuelle Repo).

## Lizenz

MIT, siehe [LICENSE](LICENSE).

Hilfe: [docs/HILFE.md](docs/HILFE.md)
