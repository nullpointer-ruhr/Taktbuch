"""Ende-zu-Ende-Test installierbare App (PWA, Playwright): Manifest und Service Worker, Start ohne Server aus dem
Speicher mit lokaler Kopie, Übertragung danach, Hinweis auf neue Version, Knopf „Installieren“, Aufräumen beim Abmelden.
"Ohne Netz" heißt hier: der Server ist gestoppt (für den Browser dasselbe wie Flugmodus).
Voraussetzung: npm install, TARGET=online python3 build.py
Aufruf: TEST_DATABASE_URL=postgres://... python3 tests/online_pwa.py"""
import asyncio, json, pathlib, re, secrets, shutil, sys, tempfile, urllib.request
from playwright.async_api import async_playwright
from online_lib import ORIGIN, ENV, totp, check, RESULT, start_server, cli, page_errors

PW = 'ein-langes-passwort'
WEB = pathlib.Path(__file__).resolve().parent.parent / 'dist' / 'online'
srv = {}

def restart(env=None):
    stop(); srv['p'] = start_server(env)

def stop():
    p = srv.pop('p', None)
    if p: p.terminate(); p.wait()

async def synced(pg, timeout=8000):
    await pg.wait_for_function("()=>document.querySelector('#tbSync')?.dataset.state==='ok'", timeout=timeout)

async def main():
    srv['p'] = start_server()
    try:
        # Ohne Browser: Manifest, Symbole, Service Worker, Kopfzeilen
        m = json.load(urllib.request.urlopen(ORIGIN + '/manifest.webmanifest'))
        check('Manifest: eigenes Fenster, Start auf /', m['display'] == 'standalone' and m['start_url'] == '/' and m['scope'] == '/')
        icons = {(i['sizes'], i['purpose']) for i in m['icons']}
        check('Manifest: Symbole 192 und 512 px, auch maskierbar', {('192x192', 'any'), ('512x512', 'any'), ('192x192', 'maskable'), ('512x512', 'maskable')} <= icons)
        check('Manifest: alle Symbole abrufbar', all(urllib.request.urlopen(ORIGIN + i['src']).status == 200 for i in m['icons']))
        r = urllib.request.urlopen(ORIGIN + '/sw.js'); sw = r.read().decode()
        check('Service Worker: eigene strikte CSP, kein Zwischenspeichern', r.headers['Content-Security-Policy'].startswith("default-src 'none'") and r.headers['Cache-Control'] == 'no-cache')
        check('Service Worker: Version und Dateiliste eingesetzt', '@@' not in sw and '/fonts/' in sw)
        r = urllib.request.urlopen(ORIGIN + '/login'); html = r.read().decode(); csp = r.headers['Content-Security-Policy']
        check("CSP erlaubt Service Worker und Manifest nur vom eigenen Server", "worker-src 'self'" in csp and "manifest-src 'self'" in csp)
        check('Seiten verweisen auf das Manifest', 'rel="manifest" href="/manifest.webmanifest"' in html)

        addr = f'pwa-{secrets.token_hex(3)}@example.org'
        link = cli('invite', addr).strip().splitlines()[-1]
        async with async_playwright() as p:
            b = await p.chromium.launch()
            ctx = await b.new_context(); pg = await ctx.new_page(); errs = []; page_errors(pg, errs)
            await pg.goto(link); await pg.wait_for_selector('#fRegister:not([hidden])')
            await pg.fill('#rEmail', addr); await pg.fill('#rPw', PW); await pg.fill('#rPw2', PW)
            await pg.click('#fRegister button'); await pg.wait_for_selector('#fSetup:not([hidden])')
            secret = (await pg.inner_text('#sSecret')).replace(' ', '')
            await pg.fill('#sCode', totp(secret)); await pg.click('#fSetup button'); await pg.wait_for_selector('#recovery:not([hidden])')
            await pg.click('#toApp'); await pg.wait_for_selector('[data-pf]')
            await pg.click('[data-pf=voll]'); await pg.wait_for_selector('#tabs .tab')
            await pg.wait_for_function("()=>!!navigator.serviceWorker.controller", timeout=15000)
            check('Service Worker installiert und steuert die App', True)
            check('Titelleiste folgt der Akzentfarbe (theme-color)', bool(await pg.evaluate("()=>document.querySelector('meta[name=\"theme-color\"]')?.content")))
            await pg.evaluate("()=>{S.demo=false;S.cfg.standardThema='PWA';S.days['2026-10-20']={t:'arbeit',s:'08:00',e:'16:30'};recompute();save()}")
            await synced(pg)
            cached = await pg.evaluate("""async()=>{const k=(await caches.keys()).find(k=>k.startsWith('taktbuch-'));
              return k ? (await (await caches.open(k)).keys()).map(r=>new URL(r.url).pathname) : []}""")
            check('Speicher: App-Seite, Schriften, Symbole, Manifest', '/' in cached and '/manifest.webmanifest' in cached and '/icon-512.png' in cached and any(c.startswith('/fonts/') for c in cached))
            check('Speicher: keine API-Antworten, keine Konto- oder Anmeldeseite', not [c for c in cached if c.startswith('/api/') or c in ('/login', '/konto', '/admin')])

            # Knopf „Installieren“, wenn der Browser die Installation anbietet (Ereignis wird hier nachgestellt)
            await pg.evaluate("()=>{const e=new Event('beforeinstallprompt');e.prompt=()=>{window.__prompted=true};e.userChoice=Promise.resolve({outcome:'accepted'});dispatchEvent(e)}")
            await pg.wait_for_selector('#tbInstall')
            await pg.click('#tbInstall')
            check('Installieren: Browser-Dialog geöffnet, Knopf verschwindet', await pg.evaluate("()=>window.__prompted===true&&!document.querySelector('#tbInstall')"))

            # Konto-Seite: Anleitung zum Installieren
            kp = await ctx.new_page(); await kp.goto(ORIGIN + '/konto'); await kp.wait_for_selector('#appCard')
            check('Konto-Seite: Hinweis „Als App installieren“ für Chrome/Edge', await kp.is_visible('#appOther') and not await kp.is_visible('#appIos'))
            await kp.close()

            # Ohne Server: Neuladen und neuer Start (wie Tippen auf das Symbol) öffnen die App mit der lokalen Kopie
            stop()
            await pg.reload(); await pg.wait_for_selector('#tabs .tab', timeout=15000)
            check('Ohne Server: App startet aus dem Speicher, Daten da', await pg.evaluate("()=>S.cfg.standardThema==='PWA'&&!!S.days['2026-10-20']"))
            await pg.evaluate("()=>{S.cfg.standardThema='ohne Netz geändert';save()}")
            # gespeichert = verzögertes Speichern ist durch (saveTimer leer) und die Änderung wartet in der Warteschlange
            await pg.wait_for_function("()=>saveTimer===null&&DB._debug().pending>0&&document.querySelector('#tbSync').dataset.state==='offline'", timeout=15000)
            check('Ohne Server: Änderung lokal gesichert, Anzeige offline', True)
            p2 = await ctx.new_page(); await p2.goto(ORIGIN + '/'); await p2.wait_for_selector('#tabs .tab', timeout=15000)
            check('Ohne Server: neuer Start zeigt auch die noch nicht übertragene Änderung', await p2.evaluate("()=>S.cfg.standardThema==='ohne Netz geändert'"))
            await p2.close()

            # Server wieder da: Änderung wird übertragen
            restart()
            await pg.evaluate("()=>dispatchEvent(new Event('online'))")
            await synced(pg, 20000)
            on_server = await pg.evaluate("async()=>(await (await fetch('/api/sync?since=0')).json()).changes.some(c=>c.c==='cfg'&&c.id==='standardThema'&&c.v==='ohne Netz geändert')")
            check('Server wieder da: Änderung von unterwegs ist übertragen', on_server)

            # Neue Version: Server liefert geänderte App-Seite und neuen Service Worker
            new = pathlib.Path(tempfile.mkdtemp()) / 'online'
            shutil.copytree(WEB, new)
            page = (new / 'taktbuch.html').read_text(encoding='utf-8')
            (new / 'taktbuch.html').write_text(page.replace('<title>Taktbuch</title>', '<title>Taktbuch</title><meta name="tb-test" content="v2">', 1), encoding='utf-8')
            swt = (new / 'sw.js').read_text(encoding='utf-8')
            (new / 'sw.js').write_text(re.sub(r"const VERSION = '([^']+)'", r"const VERSION = '\1-v2'", swt, count=1), encoding='utf-8')
            restart(dict(ENV, WEB_DIR=str(new)))
            await pg.evaluate("async()=>{const r=await navigator.serviceWorker.getRegistration();await r.update()}")
            await pg.wait_for_selector('#tbUpd', timeout=15000)
            check('Neue Version: Hinweis „Neu laden“ erscheint', True)
            check('Bis zum Klick läuft die bisherige Version weiter', await pg.locator('meta[name="tb-test"]').count() == 0)
            async with pg.expect_navigation(timeout=15000):
                await pg.click('#tbUpdGo')
            await pg.wait_for_selector('#tabs .tab')
            check('Nach „Neu laden“: neue Version aktiv, Hinweis weg', await pg.locator('meta[name="tb-test"]').count() == 1 and await pg.locator('#tbUpd').count() == 0)
            check('Nach dem Update: Daten unverändert', await pg.evaluate("()=>S.cfg.standardThema==='ohne Netz geändert'"))
            check('Alter Speicher aufgeräumt, neuer aktiv', await pg.evaluate("async()=>{const k=(await caches.keys()).filter(k=>k.startsWith('taktbuch-'));return k.length===1&&k[0].endsWith('-v2')}"))
            await synced(pg)

            # Abmelden: Speicher und Service Worker weg, danach kein Start ohne Server
            await pg.click('#tbLogout'); await pg.wait_for_url('**/login')
            left = await pg.evaluate("async()=>({c:(await caches.keys()).filter(k=>k.startsWith('taktbuch-')).length,r:(await navigator.serviceWorker.getRegistrations()).length})")
            check('Abmelden: gespeicherte App-Seite und Service Worker entfernt', left == {'c': 0, 'r': 0})
            stop()
            try:
                await pg.goto(ORIGIN + '/'); started = await pg.locator('#tabs .tab').count() > 0
            except Exception:
                started = False
            check('Nach dem Abmelden: ohne Server startet die App nicht mehr', not started)

            # erwartet: Verbindungsfehler, solange der Server gestoppt ist
            errs = [e for e in errs if not ('ERR_CONNECTION_REFUSED' in e or 'ERR_FAILED' in e or 'Failed to fetch' in e or 'Failed to load resource' in e)]
            csp = [e for e in errs if 'Content Security Policy' in e or 'Refused' in e]
            check('Keine CSP-Verstöße', not csp)
            check('Keine Skriptfehler', not [e for e in errs if e not in csp])
            for e in errs: print('  ', e[:300])
            await b.close()
    finally:
        stop()
    sys.exit(0 if RESULT['ok'] else 1)

asyncio.run(main())
