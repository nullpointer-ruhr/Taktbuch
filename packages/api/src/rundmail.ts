// Rundmail an alle Nutzer, z. B. bei einer neuen Adresse der App. Nur über die Kommandozeile (cli.ts).
import type { Db } from './db.ts';
import type { Mailer } from './mail.ts';
import { noticeMail } from './mail.ts';
import { audit } from './audit.ts';

/** Empfänger: Konten mit fertig eingerichtetem zweiten Faktor, nicht gesperrt, keine Demo-Zugänge; Admin-Konten nur auf Wunsch. */
export async function noticeRecipients(db: Db, opts: { withAdmins?: boolean } = {}): Promise<{ id: string; email: string }[]> {
  const r = await db.query<{ id: string; email: string }>(
    `SELECT id, email FROM users WHERE mfa_enabled AND locked_at IS NULL AND NOT demo AND ($1 OR kind = 'user') ORDER BY email`,
    [!!opts.withAdmins]
  );
  return r.rows;
}

/** Verschickt eine Mail je Empfänger (keine Sammel-Mail, Adressen bleiben unter sich). Fehler bei einem halten die anderen nicht auf. */
export async function sendNotice(db: Db, mailer: Mailer, recipients: { id: string; email: string }[],
  n: { subject: string; paragraphs: string[]; url: string }): Promise<{ email: string; error?: string }[]> {
  const out: { email: string; error?: string }[] = [];
  for (const u of recipients) {
    try {
      await mailer.send(noticeMail(u.email, n.subject, n.paragraphs, n.url));
      await audit(db, null, { event: 'notice_sent', ok: true, userId: u.id, email: u.email, target: n.subject.slice(0, 200) });
      out.push({ email: u.email });
    } catch (e) {
      const error = (e as Error).message;
      await audit(db, null, { event: 'notice_sent', ok: false, userId: u.id, email: u.email, target: n.subject.slice(0, 200) }).catch(() => {});
      out.push({ email: u.email, error });
    }
  }
  return out;
}
