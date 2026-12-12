#!/usr/bin/env python3
"""Vorschau der gebauten Landingpage als Bilder (nur zur Durchsicht, nicht eingecheckt).

Aufruf: python3 packages/site/build.py && python3 tests/site_preview.py preview
"""
import asyncio, functools, http.server, pathlib, sys, threading
from playwright.async_api import async_playwright

site = pathlib.Path(__file__).parent.parent / 'dist' / 'site'
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_address[1]}'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for scheme in ('light', 'dark'):
            for name, vp, scale in (('desktop', {'width': 1366, 'height': 900}, 1), ('handy', {'width': 390, 'height': 844}, 2)):
                ctx = await b.new_context(viewport=vp, device_scale_factor=scale, color_scheme=scheme, is_mobile=name == 'handy')
                pg = await ctx.new_page(); errs = []
                pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
                for path, slug in (('/de/', 'de'), ('/en/', 'en'), ('/impressum/', 'impressum'), ('/datenschutz/', 'datenschutz')):
                    if scheme == 'dark' and slug in ('impressum', 'datenschutz'): continue
                    await pg.goto(base + path); await pg.wait_for_load_state('networkidle')
                    await pg.screenshot(path=str(out / f'{slug}-{name}-{scheme}.png'), full_page=True)
                if errs: print('Konsole:', errs); sys.exit(1)
                await ctx.close()
        await b.close()
    print(len(list(out.glob('*.png'))), 'Bilder')

asyncio.run(main())
