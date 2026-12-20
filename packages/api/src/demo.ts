// Demo-Zugang (DEMO=true): Interessierte probieren Taktbuch Online ohne Konto aus.
// Jeder Besucher bekommt eine eigene Spielwiese (Konto + Organisation), sieht also nie, was andere eintippen.
// Die Beispieldaten legt die App beim ersten Start selbst an (wie bei einem leeren Konto) und speichert sie hier.
// Alle Demo-Konten werden um 00:00 Uhr deutscher Zeit gelöscht; "Demo beenden" löscht die eigene sofort.
//   GET  /demo             Einstieg für Links (Landingpage): weiter zur Anmeldeseite, die den Zugang anlegt
//   POST /api/auth/demo    Spielwiese anlegen und anmelden (nicht per GET, damit Link-Vorschauen nichts anlegen)
import type { FastifyInstance } from 'fastify';
import { randomBytes } from 'node:crypto';
import type { Config } from './config.ts';
import { tx, type Db, type Tx } from './db.ts';
import { audit } from './audit.ts';
import { createSession, readSession } from './session.ts';
import { fail } from './auth.ts';

/** Beginn des heutigen Tages in deutscher Zeit (Sommer- und Winterzeit rechnet PostgreSQL). */
const MIDNIGHT = `(date_trunc('day', now() AT TIME ZONE 'Europe/Berlin') AT TIME ZONE 'Europe/Berlin')`;
const PURGE_EVERY_MS = 60_000;

/** Demo-Konto mitsamt Daten löschen (Abmelden, nächtliches Aufräumen). */
export async function deleteDemoUser(c: Tx, userId: string) {
  await c.query(`DELETE FROM organizations o USING memberships m, users u
                  WHERE m.org_id = o.id AND u.id = m.user_id AND u.id = $1 AND u.demo`, [userId]);
  await c.query('DELETE FROM users WHERE id = $1 AND demo', [userId]);
}

/** Löscht alle Demo-Konten von vor 00:00 Uhr (all: alle). Läuft parallel nur einmal (mehrere Pods); null = lief gerade woanders. */
export async function purgeDemo(db: Db, opts: { all?: boolean } = {}): Promise<number | null> {
  const before = opts.all ? `'infinity'::timestamptz` : MIDNIGHT;
  return tx(db, async c => {
    if (!(await c.query<{ ok: boolean }>('SELECT pg_try_advisory_xact_lock(724183) AS ok')).rows[0].ok) return null;
    await c.query(`DELETE FROM organizations o USING memberships m, users u
                    WHERE m.org_id = o.id AND u.id = m.user_id AND u.demo AND u.created_at < ${before}`);
    const n = (await c.query(`DELETE FROM users WHERE demo AND created_at < ${before}`)).rowCount ?? 0;
    if (n) await audit(c, null, { event: 'demo_purge', ok: true, target: `${n} Demo-Zugänge gelöscht` });
    return n;
  });
}

export function demoRoutes(app: FastifyInstance, db: Db, cfg: Config) {
  app.get('/demo', async (_req, reply) => reply.header('X-Robots-Tag', 'noindex').redirect('/login#demo'));

  app.post('/api/auth/demo', { config: { rateLimit: { max: 5, timeWindow: '1 minute' } } }, async (req, reply) => {
    if (!cfg.demo) fail(404, 'Die Demo ist auf diesem Server ausgeschaltet.');
    if (await readSession(db, cfg, req)) return { ok: true };   // schon angemeldet (eigene Spielwiese oder echtes Konto)
    const today = await db.query<{ n: number }>(`SELECT count(*)::int AS n FROM audit_log WHERE event = 'demo_start' AND at >= ${MIDNIGHT}`);
    if (today.rows[0].n >= (cfg.demoDailyMax ?? 500)) fail(503, 'Die Demo ist für heute ausgelastet. Bitte morgen erneut versuchen.');
    // Adresse nur als eindeutiger Name; .invalid ist nie zustellbar. Passwort "!" ist kein gültiger Hash: Login damit unmöglich.
    const email = `demo-${randomBytes(8).toString('hex')}@demo.invalid`;
    await tx(db, async c => {
      const u = await c.query<{ id: string }>(`INSERT INTO users (email, password_hash, kind, mfa_enabled, demo) VALUES ($1, '!', 'user', true, true) RETURNING id`, [email]);
      const o = await c.query<{ id: string }>(`INSERT INTO organizations (name) VALUES ('Demo') RETURNING id`);
      await c.query(`INSERT INTO memberships (user_id, org_id, role) VALUES ($1, $2, 'owner')`, [u.rows[0].id, o.rows[0].id]);
      await audit(c, req, { event: 'demo_start', ok: true, userId: u.rows[0].id, email });
      await createSession(c, cfg, req, reply, u.rows[0].id);
    });
    return { ok: true };
  });

  if (!cfg.demo) return;
  // Nächtliches Zurücksetzen: jede Minute prüfen, ob es Demo-Konten von vor 00:00 Uhr gibt. Verpasst nichts,
  // auch wenn der Server um Mitternacht gerade neu startet, und braucht keinen CronJob.
  const run = () => purgeDemo(db).catch(e => app.log.warn(e, 'Demo-Zugänge nicht gelöscht'));
  const timer = setInterval(run, PURGE_EVERY_MS); timer.unref();
  app.addHook('onReady', async () => { void run(); });
  app.addHook('onClose', async () => { clearInterval(timer); });
}
