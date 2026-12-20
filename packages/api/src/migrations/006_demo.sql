-- Demo-Zugänge: je Besucher ein kurzlebiges Konto mit eigener Organisation, ohne Passwort und ohne zweiten Faktor.
-- Anmeldung nur über POST /api/auth/demo; alle Demo-Konten werden nachts um 00:00 (Europe/Berlin) gelöscht.
ALTER TABLE users ADD COLUMN demo boolean NOT NULL DEFAULT false;
CREATE INDEX users_demo_created ON users (created_at) WHERE demo;
