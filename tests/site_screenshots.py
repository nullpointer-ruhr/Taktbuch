#!/usr/bin/env python3
"""Screenshots der App mit Beispieldaten für die Landingpage (packages/site/img).

Aufruf: python3 build.py && python3 tests/site_screenshots.py dist/taktbuch.html packages/site/img
Nur erfundene Beispieldaten (makeDemo der App), nie echte Daten.
"""
import asyncio, json, os, pathlib, sys
from playwright.async_api import async_playwright

src = pathlib.Path(sys.argv[1]).resolve()
out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
url = src.as_uri()
VIEWS = {'heute': 'heute', 'kalender': 'urlaub', 'auswertung': 'auswertung'}

async def prepare(pg, lang):
    # Keine Update-Prüfung bei GitHub, kein Hinweis „neue Version“
    await pg.route('https://api.github.com/**', lambda r: r.fulfill(status=404, body=''))
    await pg.add_init_script(f"localStorage.setItem('zeitwerk-lang', {json.dumps(lang)})")
    await pg.goto(url); await pg.wait_for_selector('[data-pf]')
    await pg.click('[data-pf=voll]'); await pg.wait_for_selector('#tabs .tab')
    await pg.evaluate("()=>{makeDemo(); S.cfg.darstellung='hell'; commit()}")
    await pg.wait_for_timeout(600)

async def last_workday(pg):
    # Heute kann ein Wochenende sein: den letzten Tag mit Arbeitszeit und Tätigkeiten zeigen
    await pg.evaluate("()=>{const k=Object.keys(S.days).filter(k=>S.days[k].s&&S.acts.some(a=>a.d===k)).sort().pop(); if (k) go(k)}")
    await pg.wait_for_timeout(400)

async def hide_banners(pg):
    await pg.evaluate("()=>{for (const id of ['banner','bkbanner','newbanner','updbanner']) { const e=document.getElementById(id); if (e) e.hidden=true }}")

root = pathlib.Path(__file__).resolve().parent.parent

async def main():
    async with async_playwright() as p:
        for lang in ('de', 'en'):
            # Browsersprache bestimmt das Format der Zeitfelder (24 h statt AM/PM)
            loc = 'de_DE' if lang == 'de' else 'en_GB'
            b = await p.chromium.launch(args=['--lang=' + loc.replace('_', '-')], env={**os.environ, 'LANG': loc + '.UTF-8', 'LANGUAGE': loc, 'LC_ALL': loc + '.UTF-8'})
            ctx = await b.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light', locale='de-DE' if lang == 'de' else 'en-GB')
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await prepare(pg, lang)
            for name, tab in VIEWS.items():
                await pg.click(f'#tabs button[data-v={tab}]'); await pg.wait_for_timeout(500)
                if tab == 'heute': await last_workday(pg)
                await hide_banners(pg)
                await pg.screenshot(path=str(out / f'{name}-{lang}.png'))
            await ctx.close()

            m = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme='light', locale='de-DE' if lang == 'de' else 'en-GB')
            pg = await m.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await prepare(pg, lang)
            await pg.click('#tabs button[data-v=heute]'); await pg.wait_for_timeout(500); await last_workday(pg); await hide_banners(pg)
            await pg.screenshot(path=str(out / f'mobil-{lang}.png'))
            await m.close()

            # Vorschaubild für geteilte Links (Open Graph, 1200x630): Logo, Satz, Screenshot
            import base64
            logo = (root / 'packages/web/brand/taktbuch-online.svg').read_text(encoding='utf-8')
            shot = base64.b64encode((out / f'heute-{lang}.png').read_bytes()).decode()
            line = ('Arbeitszeit, Überstunden und Urlaub im Blick' if lang == 'de' else 'Working hours, overtime and vacation at a glance')
            og = await b.new_page(viewport={'width': 1200, 'height': 630})
            await og.set_content(f'''<html><body style="margin:0;width:1200px;height:630px;overflow:hidden;background:#EAEDF2;font-family:'IBM Plex Sans Condensed',system-ui,sans-serif">
              <div style="position:absolute;left:64px;top:64px;width:120px;height:120px">{logo}</div>
              <div style="position:absolute;left:64px;top:220px;width:430px;font-size:64px;font-weight:700;color:#14161A;line-height:1.05">Taktbuch</div>
              <div style="position:absolute;left:64px;top:310px;width:430px;font-size:36px;font-weight:600;color:#3A3F47;line-height:1.2">{line}</div>
              <img src="data:image/png;base64,{shot}" style="position:absolute;left:540px;top:70px;width:820px;border-radius:14px;box-shadow:0 20px 50px rgba(0,0,0,.18)">
            </body></html>''')
            await og.wait_for_timeout(300)
            await og.screenshot(path=str(out / f'og-{lang}.png'))
            await og.close()
            await b.close()
            if errs:
                print('Fehler in der Seite:', errs); sys.exit(1)
    for f in sorted(out.glob('*.png')):
        print(f.name, f.stat().st_size // 1024, 'KB')

asyncio.run(main())
