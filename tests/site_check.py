#!/usr/bin/env python3
"""Prüft die gebaute Landingpage (dist/site) ohne Browser.

Aufruf: python3 packages/site/build.py && python3 tests/site_check.py [--live]
  --live  zusätzlich: keine offenen Platzhalter in Impressum/Datenschutz (vor dem Veröffentlichen)

Geprüft: Sprache, Titel, Beschreibung; keine Skripte, keine Inline-Styles (CSP style-src 'self');
keine Ressourcen von fremden Servern; alle internen Links und Bilder zeigen auf vorhandene Dateien.
"""
import json, pathlib, re, sys
from html.parser import HTMLParser

site = pathlib.Path(__file__).parent.parent / 'dist' / 'site'
live = '--live' in sys.argv
ok = True
def check(name, cond):
    global ok
    print(('OK   ' if cond else 'FAIL ') + name)
    ok &= bool(cond)

ALLOWED_LINK = re.compile(r'^(https://(app\.taktbuch\.de|github\.com/nullpointer-ruhr/Taktbuch|www\.taktbuch\.de)(/|$)|mailto:taktbuch@pm\.me)')

class P(HTMLParser):
    def __init__(self):
        super().__init__(); self.tags = []; self.title = ''; self._t = False
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs))); self._t = tag == 'title'
    def handle_endtag(self, tag): self._t = False
    def handle_data(self, d):
        if self._t: self.title += d

def resolve(href):
    p = href.split('#')[0].split('?')[0]
    if not p: return True
    f = site / p.lstrip('/')
    return f.is_file() or (f / 'index.html').is_file()

pages = sorted(site.rglob('*.html'))
check('Seiten gebaut', len(pages) >= 5)
for page in pages:
    rel = page.relative_to(site).as_posix(); src = page.read_text(encoding='utf-8')
    p = P(); p.feed(src)
    html = [a for t, a in p.tags if t == 'html']
    check(f'{rel}: lang gesetzt', html and html[0].get('lang') in ('de', 'en'))
    check(f'{rel}: Titel', p.title.strip())
    if rel in ('de/index.html', 'en/index.html'):
        check(f'{rel}: Beschreibung', any(t == 'meta' and a.get('name') == 'description' and a.get('content') for t, a in p.tags))
    check(f'{rel}: kein JavaScript', not any(t == 'script' and a.get('type') != 'application/ld+json' for t, a in p.tags) and not re.search(r'\son\w+=', src))
    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', src, re.S):
        try: json.loads(ld); ok = True
        except ValueError: ok = False
        check(f'{rel}: strukturierte Daten gültig', ok)
    check(f'{rel}: keine Inline-Styles', not any(t == 'style' or 'style' in a for t, a in p.tags))
    bad = []
    for t, a in p.tags:
        for attr in ('src', 'href'):
            v = a.get(attr)
            if not v: continue
            if v.startswith(('http://', 'https://', 'mailto:', '//')):
                if t != 'a' and not v.startswith('https://www.taktbuch.de/'): bad.append(f'{t} {v} (fremde Ressource)')
                elif t == 'a' and not ALLOWED_LINK.match(v): bad.append(f'Link {v}')
            elif not resolve(v if v.startswith('/') else '/' + (page.parent.relative_to(site) / v).as_posix()):
                bad.append(f'{v} fehlt')
    check(f'{rel}: Links und Dateien' + (': ' + '; '.join(bad) if bad else ''), not bad)
    if live:
        check(f'{rel}: keine offenen Platzhalter', 'class="todo"' not in src)
    elif 'class="todo"' in src:
        print(f'HINWEIS {rel}: offene Platzhalter (vor dem Veröffentlichen füllen)')

css = (site / 'site.css').read_text(encoding='utf-8')
check('CSS: keine fremden URLs', not re.search(r'url\((["\']?)https?:', css))
for m in re.findall(r"url\('(/[^']+)'\)", css):
    check(f'CSS: {m} vorhanden', (site / m.lstrip('/')).is_file())
print('Ergebnis:', 'alles OK' if ok else 'FEHLER'); sys.exit(0 if ok else 1)
