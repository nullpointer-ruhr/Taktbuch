#!/usr/bin/env python3
"""Baut die Landingpage www.taktbuch.de nach dist/site/ (statisch, ohne JavaScript).

Aufruf:   python3 packages/site/build.py
Optional: SITE_SIGNUP=self   Knopf „Konto anlegen“ zur Selbst-Registrierung in der App (Standard)
          SITE_SIGNUP=mail   Knopf „Zugang anfragen“ per Mail (falls die Registrierung ausgeschaltet ist)
          SITE_DEMO=off      ohne Knopf „Live-Demo ansehen“ (falls die App ohne DEMO=true läuft); Standard on

Unabhängig vom App-Build (build.py): eigenes Image, eigene Auslieferung, damit Wartung der App die Seite nicht trifft.
"""
import hashlib, os, pathlib, shutil, sys

here = pathlib.Path(__file__).parent
root = here.parent.parent
out = root / 'dist' / 'site'
APP = 'https://app.taktbuch.de'
MAIL = 'taktbuch@pm.me'

PAGES = ['de/index.html', 'en/index.html', 'impressum/index.html', 'datenschutz/index.html', '404.html']
FONTS = ['IBMPlexSans-Regular', 'IBMPlexSans-Medium', 'IBMPlexSans-SemiBold', 'IBMPlexSansCondensed-SemiBold', 'IBMPlexSansCondensed-Bold']
SHOTS = [f'{n}-{l}.png' for n in ('heute', 'kalender', 'auswertung', 'mobil', 'og') for l in ('de', 'en')]

mode = os.environ.get('SITE_SIGNUP', 'self')
if mode not in ('mail', 'self'):
    sys.exit(f'SITE_SIGNUP={mode!r}: erlaubt sind mail und self')
demo = os.environ.get('SITE_DEMO', 'on')
if demo not in ('on', 'off'):
    sys.exit(f'SITE_DEMO={demo!r}: erlaubt sind on und off')
# Demo-Zugang der App (/demo legt je Besucher eine eigene Spielwiese an); nofollow, damit Suchmaschinen keine anlegen
DEMO = {
    'de': f'<a class="btn" href="{APP}/demo" rel="nofollow">Live-Demo ansehen</a>',
    'en': f'<a class="btn" href="{APP}/demo" rel="nofollow">Try the live demo</a>',
}
SIGNUP = {
    'mail': {
        'de': (f'<a class="btn primary" href="mailto:{MAIL}?subject=Zugang%20zu%20Taktbuch%20Online">Zugang zu Taktbuch Online anfragen</a>',
               f'<a class="btn online" href="mailto:{MAIL}?subject=Zugang%20zu%20Taktbuch%20Online">Zugang anfragen</a><a class="btn" href="{APP}/login">Anmelden</a>'),
        'en': (f'<a class="btn primary" href="mailto:{MAIL}?subject=Access%20to%20Taktbuch%20Online">Request access to Taktbuch Online</a>',
               f'<a class="btn online" href="mailto:{MAIL}?subject=Access%20to%20Taktbuch%20Online">Request access</a><a class="btn" href="{APP}/login">Sign in</a>'),
    },
    'self': {
        'de': (f'<a class="btn primary" href="{APP}/login#registrieren">Taktbuch Online: Konto anlegen</a>',
               f'<a class="btn online" href="{APP}/login#registrieren">Konto anlegen</a><a class="btn" href="{APP}/login">Anmelden</a>'),
        'en': (f'<a class="btn primary" href="{APP}/login#registrieren">Taktbuch Online: create account</a>',
               f'<a class="btn online" href="{APP}/login#registrieren">Create account</a><a class="btn" href="{APP}/login">Sign in</a>'),
    },
}

if out.exists():
    shutil.rmtree(out)
(out / 'fonts').mkdir(parents=True)
(out / 'img').mkdir()

css = (here / 'site.css').read_text(encoding='utf-8')
asset_version = hashlib.sha256(css.encode()).hexdigest()[:10]
(out / 'site.css').write_text(css, encoding='utf-8')

for p in PAGES:
    html = (here / p).read_text(encoding='utf-8').replace('@@ASSET_VERSION@@', asset_version)
    lang = 'en' if p.startswith('en/') else 'de'
    hero, variant = SIGNUP[mode][lang]
    html = html.replace('<!--@@SIGNUP_HERO@@-->', hero).replace('<!--@@SIGNUP_VARIANT@@-->', variant)
    html = html.replace('<!--@@DEMO_HERO@@-->', DEMO[lang] if demo == 'on' else '')
    assert '@@' not in html, f'{p}: Platzhalter übrig'
    (out / p).parent.mkdir(parents=True, exist_ok=True)
    (out / p).write_text(html, encoding='utf-8')

web = root / 'packages' / 'web'
for f in FONTS:
    shutil.copy(web / 'fonts' / f'{f}.woff2', out / 'fonts')
shutil.copy(web / 'fonts' / 'OFL.txt', out / 'fonts')
for f in ('favicon.ico', 'apple-touch-icon.png'):
    shutil.copy(web / 'brand' / f, out / f)
shutil.copy(web / 'brand' / 'taktbuch-online.svg', out / 'img' / 'logo.svg')
shutil.copy(web / 'brand' / 'taktbuch-lokal.svg', out / 'img' / 'logo-lokal.svg')

missing = []
for s in SHOTS:
    src = here / 'img' / s
    if src.exists():
        shutil.copy(src, out / 'img' / s)
    else:
        missing.append(s)

(out / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: https://www.taktbuch.de/sitemap.xml\n', encoding='utf-8')
urls = ['https://www.taktbuch.de/de/', 'https://www.taktbuch.de/en/', 'https://www.taktbuch.de/impressum/', 'https://www.taktbuch.de/datenschutz/']
(out / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                 + ''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n', encoding='utf-8')

print(f'dist/site  Anmeldung: {mode}  Demo: {demo}  CSS {asset_version}')
if missing:
    print('Screenshots fehlen (tests/site_screenshots.py):', ', '.join(missing))
