// Verwaltung über die Kommandozeile, im Cluster z. B.:
//   kubectl -n taktbuch-staging exec deploy/taktbuch-app -- node packages/api/src/cli.ts invite mella@example.org
//   kubectl -n taktbuch-staging exec deploy/taktbuch-app -- node packages/api/src/cli.ts admin taktbuch@pm.me
//   kubectl -n taktbuch-staging exec deploy/taktbuch-app -- node packages/api/src/cli.ts change-email alt@example.org neu@example.org
//   kubectl -n taktbuch exec deploy/taktbuch-app -- node packages/api/src/cli.ts rundmail 'Betreff' 'Absatz 1' 'Absatz 2'            (Vorschau)
//   kubectl -n taktbuch exec deploy/taktbuch-app -- node packages/api/src/cli.ts rundmail 'Betreff' 'Absatz 1' 'Absatz 2' --senden
//   kubectl -n taktbuch exec deploy/taktbuch-app -- node packages/api/src/cli.ts demo-reset
import { createPool, migrate } from './db.ts';
import { createInvite } from './auth.ts';
import { createMailer, emailChangedMail } from './mail.ts';
import { changeEmailDirect } from './account.ts';
import { noticeRecipients, sendNotice } from './rundmail.ts';
import { loadConfig } from './config.ts';
import { purgeDemo } from './demo.ts';

const [cmd, ...args] = process.argv.slice(2);
const url = process.env.DATABASE_URL;
if (!url) { console.error('DATABASE_URL fehlt'); process.exit(2); }
const db = createPool(url);

try {
  if (cmd === 'migrate') {
    const done = await migrate(db, m => console.log(m));
    if (!done.length) console.log('Schema ist aktuell.');
  } else if (cmd === 'invite' || cmd === 'admin') {
    const origin = process.env.PUBLIC_ORIGIN;
    if (!origin) throw new Error('PUBLIC_ORIGIN fehlt');
    const email = args.find(a => !a.startsWith('--')) ?? null;
    const days = Number(args.find(a => a.startsWith('--days='))?.slice(7) ?? 7);
    const mailer = createMailer(loadConfig({ ...process.env, TOTP_KEY: process.env.TOTP_KEY || Buffer.alloc(32).toString('base64') }));
    const kind = cmd === 'admin' ? 'admin' : 'user';
    if (kind === 'admin' && !email) throw new Error('Für ein Admin-Konto bitte eine E-Mail-Adresse angeben.');
    const { link, mailed, mailError } = await createInvite(db, { publicOrigin: origin.replace(/\/$/, '') }, email, days, mailer, { kind });
    console.log(`${kind === 'admin' ? 'Einladung für ein ADMIN-Konto' : 'Einladung'}${email ? ' für ' + email : ''}, gültig ${days} Tage, einmal verwendbar.`);
    if (mailError) console.log(`Mailversand fehlgeschlagen: ${mailError}`);
    console.log(mailed ? 'Mail ist verschickt. Link zur Sicherheit:' : mailError ? 'Link selbst weitergeben:' : (mailer ? 'Ohne E-Mail-Adresse keine Mail. Link:' : 'Kein Mailversand eingerichtet (SMTP_URL). Link selbst weitergeben:'));
    console.log(link);
  } else if (cmd === 'change-email') {
    const [from, to] = args.filter(a => !a.startsWith('--'));
    if (!from || !to) throw new Error('Aufruf: change-email <alte Adresse> <neue Adresse>');
    const r = await changeEmailDirect(db, from, to);
    console.log(`Konto läuft jetzt über ${r.newEmail} (vorher ${r.oldEmail}). Anmeldung ab sofort mit der neuen Adresse.`);
    const mailer = createMailer(loadConfig({ ...process.env, TOTP_KEY: process.env.TOTP_KEY || Buffer.alloc(32).toString('base64') }));
    if (mailer && !args.includes('--no-mail')) {
      await mailer.send(emailChangedMail(r.oldEmail, r.newEmail))
        .then(() => console.log(`Hinweis an ${r.oldEmail} verschickt.`))
        .catch(e => console.log(`Hinweis an die alte Adresse nicht verschickt: ${(e as Error).message}`));
    }
  } else if (cmd === 'rundmail') {
    // Texte als Argumente (nicht über stdin: kubectl exec -i reicht das Dateiende nicht zuverlässig weiter).
    const [subject, ...paragraphs] = args.filter(a => !a.startsWith('--'));
    if (!subject || !paragraphs.length) throw new Error("Aufruf: rundmail '<Betreff>' '<Absatz>' ['<Absatz>' ...] [--senden] [--mit-admin]");
    const origin = process.env.PUBLIC_ORIGIN;
    if (!origin) throw new Error('PUBLIC_ORIGIN fehlt');
    const url = origin.replace(/\/$/, '') + '/';
    const recipients = await noticeRecipients(db, { withAdmins: args.includes('--mit-admin') });
    console.log(`Betreff: ${subject}\n\n${paragraphs.join('\n\n')}\n\nKnopf „Taktbuch öffnen“: ${url}\n`);
    console.log(`${recipients.length} Empfänger (eingerichtet, nicht gesperrt${args.includes('--mit-admin') ? ', mit Admin-Konten' : ', ohne Admin-Konten'}):`);
    for (const r of recipients) console.log('  ' + r.email);
    if (!args.includes('--senden')) {
      console.log('\nNur Vorschau, nichts verschickt. Zum Senden denselben Befehl mit --senden.');
    } else {
      const mailer = createMailer(loadConfig({ ...process.env, TOTP_KEY: process.env.TOTP_KEY || Buffer.alloc(32).toString('base64') }));
      if (!mailer) throw new Error('Kein Mailversand eingerichtet (SMTP).');
      const res = await sendNotice(db, mailer, recipients, { subject, paragraphs, url });
      for (const r of res) console.log(r.error ? `  FEHLER ${r.email}: ${r.error}` : `  verschickt: ${r.email}`);
      const bad = res.filter(r => r.error).length;
      console.log(`${res.length - bad} verschickt, ${bad} Fehler.`);
      if (bad) process.exitCode = 1;
    }
  } else if (cmd === 'demo-reset') {
    // Sonst geschieht das jede Nacht um 00:00 Uhr von selbst (DEMO=true)
    const n = await purgeDemo(db, { all: true });
    console.log(n === null ? 'Das Aufräumen läuft gerade auf dem Server, bitte gleich noch einmal.' : `${n} Demo-Zugänge gelöscht.`);
  } else {
    console.log('Befehle:\n  migrate\n  invite [email] [--days=7]   Einladung für ein Nutzerkonto\n  admin <email> [--days=7]    Einladung für ein Admin-Konto (Verwaltung, keine Stundendaten)\n  change-email <alt> <neu> [--no-mail]   Adresse direkt ändern, ohne Bestätigungslink\n  rundmail <Betreff> <Absatz>... [--senden] [--mit-admin]   Mail an alle eingerichteten Nutzer (ohne --senden nur Vorschau)\n  demo-reset   alle Demo-Zugänge sofort löschen (sonst nachts um 00:00 Uhr)');
    process.exitCode = cmd ? 2 : 0;
  }
} catch (e) {
  console.error((e as Error).message);
  process.exitCode = 1;
} finally {
  await db.end();
}
