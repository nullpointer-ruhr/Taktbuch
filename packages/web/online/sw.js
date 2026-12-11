/* Service Worker von Taktbuch Online: damit die App installiert werden kann und auch ohne Netz startet.
   - Gespeichert wird nur die App-Hülle: die App-Seite "/" (für alle Nutzer gleich, ohne Daten), Schriften, Symbole, Manifest.
   - "/" kommt zuerst vom Server (prüft die Anmeldung, liefert die neueste Version). Nur wenn er nicht antwortet,
     startet die App aus dem Speicher und arbeitet mit ihrer lokalen Kopie (IndexedDB) weiter.
   - /api/*, Anmelde-, Konto- und Verwaltungsseite laufen nie über den Speicher.
   - Eine neue Version wartet, bis die App sie übernimmt (Hinweis „Neu laden“), statt mitten in der Arbeit zu wechseln.
   build.py setzt Version und Dateiliste ein; die Version ändert sich mit jedem Build der App-Seite. */
const VERSION = '@@SW_VERSION@@';
const CACHE = 'taktbuch-' + VERSION;
const SHELL = '/';
const STATIC = /*@@SW_STATIC@@*/[];
const NET_TIMEOUT_MS = 4000;

/** App-Seite holen und speichern, wenn der Server sie wirklich ausliefert (nicht bei Umleitung zur Anmeldung). */
async function fetchShell(req) {
  const res = await fetch(req || new Request(SHELL, { redirect: 'manual', cache: 'no-store' }));
  if (res.ok && res.type === 'basic' && !res.redirected) {
    const c = await caches.open(CACHE);
    await c.put(SHELL, res.clone());
  }
  return res;
}

self.addEventListener('install', ev => {
  ev.waitUntil((async () => {
    const c = await caches.open(CACHE);
    await c.addAll(STATIC);
    try { await fetchShell(); } catch (e) { /* ohne Verbindung: App-Seite kommt beim nächsten Start dazu */ }
    if (!self.registration.active) await self.skipWaiting();   // erste Installation: sofort aktiv, sonst wartet sie auf die App
  })());
});

self.addEventListener('activate', ev => {
  ev.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('taktbuch-') && k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener('message', ev => {
  if (ev.data && ev.data.type === 'activate') self.skipWaiting();
});

self.addEventListener('fetch', ev => {
  const req = ev.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return;

  if (req.mode === 'navigate' && url.pathname === SHELL) {
    ev.respondWith((async () => {
      const net = fetchShell(req);
      net.catch(() => { });   // gewinnt der Speicher, wird ein späterer Netzfehler nicht mehr gebraucht
      const timeout = new Promise(res => setTimeout(res, NET_TIMEOUT_MS, null));
      let res = null;
      try { res = await Promise.race([net, timeout]); } catch (e) { /* Server nicht erreichbar */ }
      if (res && res.status < 500) return res;   // auch Umleitung zur Anmeldung (Sitzung abgelaufen, Server erreichbar)
      const cached = await caches.match(SHELL, { cacheName: CACHE });
      return cached || res || net;   // nichts gespeichert: Antwort bzw. Fehlerseite wie ohne Service Worker
    })());
    return;
  }

  if (STATIC.includes(url.pathname)) {
    ev.respondWith(caches.match(url.pathname, { cacheName: CACHE }).then(r => r || fetch(req)));
  }
  // alles andere (Anmeldung, Konto, Verwaltung, Status): normal übers Netz
});
