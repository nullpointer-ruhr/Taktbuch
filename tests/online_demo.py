"""Ende-zu-Ende-Test Demo-Zugang von Taktbuch Online (Playwright, DEMO=true): Einstieg über /demo,
Beispieldaten werden gespeichert, Besucher sind getrennt, keine Konto-Seite, Zurücksetzen startet eine neue Demo,
„Eigenes Konto anlegen“ und „Demo beenden“ löschen die Spielwiese.
Voraussetzung: npm install, TARGET=online python3 build.py
Aufruf: TEST_DATABASE_URL=postgres://... python3 tests/online_demo.py"""
import asyncio, sys
from playwright.async_api import async_playwright
from online_lib import ORIGIN, ENV, check, cli, page_errors, real_errors, RESULT, start_server

ENV['DEMO'] = 'true'

async def synced(page, timeout=10000):
    await page.wait_for_function("()=>document.querySelector('#tbSync')?.dataset.state==='ok'", timeout=timeout)

async def open_demo(ctx, errs):
    page = await ctx.new_page(); page_errors(page, errs)
    await page.goto(ORIGIN + '/demo'); await page.wait_for_selector('#tabs .tab')
    await synced(page)
    return page

async def main():
    server = start_server()
    try:
        cli('demo-reset')   # Reste früherer Läufe
        async with async_playwright() as p:
            b = await p.chromium.launch()
            errs = []
            ctx = await b.new_context(); lp = await ctx.new_page(); page_errors(lp, errs)
            await lp.goto(ORIGIN + '/login'); await lp.wait_for_selector('#demoWrap:not([hidden])')
            check('Anmeldeseite: „Ohne Konto ausprobieren“ sichtbar', True)
            await lp.close()

            a = await open_demo(ctx, errs)
            check('Demo: direkt in der App, ohne Anmeldung', a.url == ORIGIN + '/')
            check('Demo: Hinweis mit Knopf „Eigenes Konto anlegen“', 'Demo.' in await a.inner_text('#banner') and await a.inner_text('#tbDemoSignup') == 'Eigenes Konto anlegen')
            check('Demo: kein Knopf „Konto“, Abmelden heißt „Demo beenden“', await a.query_selector('#tbKonto') is None and await a.inner_text('#tbLogout') == 'Demo beenden')
            n = await a.evaluate("()=>Object.keys(S.days).length")
            check('Demo: Beispieldaten vorhanden und gespeichert', n > 100 and await a.evaluate("()=>!S.demo&&DB._debug().pending===0"))
            await a.evaluate("()=>{S.cfg.standardThema='Besucher A';recompute();save()}")
            await a.wait_for_timeout(1500); await synced(a)
            await a.reload(); await a.wait_for_selector('#tabs .tab'); await synced(a)
            check('Demo: Änderung bleibt nach Neuladen', await a.evaluate("()=>S.cfg.standardThema==='Besucher A'") and await a.evaluate("()=>Object.keys(S.days).length") == n)
            org_a = await a.evaluate("()=>localStorage.getItem('tb-org')")

            await a.goto(ORIGIN + '/konto'); await a.wait_for_selector('#tabs .tab')
            check('Demo: Konto-Seite führt zurück in die App', a.url == ORIGIN + '/')

            ctx2 = await b.new_context()
            bp = await open_demo(ctx2, errs)
            check('Zweiter Besucher: eigene Spielwiese, sieht Änderungen von A nicht', await bp.evaluate("()=>S.cfg.standardThema!=='Besucher A'")
                  and await bp.evaluate("()=>localStorage.getItem('tb-org')") != org_a)

            # Nächtliches Zurücksetzen (hier sofort): offene Seite meldet es, Neuladen startet eine neue Demo
            out = cli('demo-reset')
            check('CLI demo-reset löscht beide Demos', out.startswith('2 '))
            await a.evaluate("()=>document.dispatchEvent(new Event('visibilitychange'))")
            await a.evaluate("()=>{S.cfg.standardThema='nach Reset';recompute();save()}")
            await a.wait_for_selector('#tbSave .banner', timeout=10000)
            check('Nach dem Zurücksetzen: Hinweis „Neue Demo starten“', 'Neue Demo starten' in await a.inner_text('#tbSave'))
            await a.click('#tbSave a'); await a.wait_for_selector('#tabs .tab'); await synced(a)
            org_new = await a.evaluate("()=>localStorage.getItem('tb-org')")
            check('Neue Demo: frische Beispieldaten, neue Spielwiese', org_new != org_a and await a.evaluate("()=>S.cfg.standardThema!=='Besucher A'&&Object.keys(S.days).length>100"))
            check('Alte lokale Kopie weggeräumt', 'taktbuch-sync-' + org_a not in [d['name'] for d in await a.evaluate("async()=>indexedDB.databases()")])

            # „Demo beenden“
            await a.click('#tbLogout'); await a.wait_for_selector('#fLogin:not([hidden])')
            me = await a.evaluate("async()=>(await fetch('/api/me')).status")
            check('Demo beenden: abgemeldet, lokale Kopie weg', me == 401 and await a.evaluate("()=>localStorage.getItem('tb-org')") is None)

            # „Eigenes Konto anlegen“ beim zweiten Besucher (Spielwiese ist schon weg: neue starten, dann Knopf)
            await bp.goto(ORIGIN + '/demo'); await bp.wait_for_selector('#tbDemoSignup'); await synced(bp)
            await bp.click('#tbDemoSignup'); await bp.wait_for_selector('#fSignup:not([hidden])')
            check('Eigenes Konto anlegen: Registrierung, Demo beendet', await bp.evaluate("async()=>(await fetch('/api/me')).status") == 401)
            left = cli('demo-reset')
            check('Keine Demo-Zugänge übrig', left.startswith('0 '))

            errs = [e for e in real_errors(errs) if 'net::ERR_ABORTED' not in e]
            check('Keine Skriptfehler, keine CSP-Verstöße', not errs)
            for e in errs: print('  ', e[:300])
            await b.close()
    finally:
        server.terminate()
    sys.exit(0 if RESULT['ok'] else 1)

asyncio.run(main())
