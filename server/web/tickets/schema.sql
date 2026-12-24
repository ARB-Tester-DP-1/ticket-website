-- Alle Zeiten: UTC, ISO 8601 mit Mikrosekunden (als Text sortierbar)
CREATE TABLE IF NOT EXISTS nutzer (
    id INTEGER PRIMARY KEY,
    anmeldename TEXT NOT NULL UNIQUE,
    anzeigename TEXT NOT NULL,
    passwort_hash TEXT NOT NULL,
    rolle TEXT NOT NULL CHECK (rolle IN ('nutzer', 'admin')),
    aktiv INTEGER NOT NULL DEFAULT 1 CHECK (aktiv IN (0, 1)),
    passwort_aendern INTEGER NOT NULL DEFAULT 1 CHECK (passwort_aendern IN (0, 1)),
    design TEXT NOT NULL DEFAULT 'xp',
    erstellt_am TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sitzungen (
    token_hash TEXT PRIMARY KEY,
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    csrf_token TEXT NOT NULL,
    meldung TEXT NOT NULL DEFAULT '',
    erstellt_am TEXT NOT NULL,
    laeuft_ab_am TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS anmeldeversuche (
    id INTEGER PRIMARY KEY,
    anmeldename TEXT NOT NULL,
    ip TEXT NOT NULL,
    zeitpunkt TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_versuche ON anmeldeversuche (ip, zeitpunkt);

CREATE TABLE IF NOT EXISTS kategorien (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    aktiv INTEGER NOT NULL DEFAULT 1 CHECK (aktiv IN (0, 1)),
    reihenfolge INTEGER NOT NULL DEFAULT 0
);

-- AUTOINCREMENT: Ticketnummern werden nie erneut vergeben
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titel TEXT NOT NULL,
    beschreibung TEXT NOT NULL,
    kategorie_id INTEGER NOT NULL REFERENCES kategorien(id),
    prioritaet TEXT NOT NULL CHECK (prioritaet IN ('niedrig', 'normal', 'hoch', 'dringend')),
    status TEXT NOT NULL DEFAULT 'offen'
        CHECK (status IN ('offen', 'in Arbeit', 'wartet auf Rückmeldung', 'erledigt')),
    ersteller_id INTEGER NOT NULL REFERENCES nutzer(id),
    erstellt_am TEXT NOT NULL,
    geaendert_am TEXT NOT NULL,
    bestaetigt_am TEXT
);
CREATE INDEX IF NOT EXISTS idx_tickets_ersteller ON tickets (ersteller_id);

CREATE TABLE IF NOT EXISTS kommentare (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    autor_id INTEGER NOT NULL REFERENCES nutzer(id),
    text TEXT NOT NULL,
    erstellt_am TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_kommentare ON kommentare (ticket_id);

-- Eigene Tabelle, damit Abfragen fuer Nutzer diese Texte nie mitliefern
CREATE TABLE IF NOT EXISTS interne_notizen (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    autor_id INTEGER NOT NULL REFERENCES nutzer(id),
    text TEXT NOT NULL,
    erstellt_am TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notizen ON interne_notizen (ticket_id);

CREATE TABLE IF NOT EXISTS anhaenge (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    kommentar_id INTEGER REFERENCES kommentare(id),  -- leer = gehoert zur Beschreibung
    dateiname TEXT NOT NULL,
    speichername TEXT NOT NULL UNIQUE,
    typ TEXT NOT NULL,
    groesse INTEGER NOT NULL,
    erstellt_am TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_anhaenge ON anhaenge (ticket_id);

CREATE TABLE IF NOT EXISTS aenderungen (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    feld TEXT NOT NULL,
    alt TEXT NOT NULL,
    neu TEXT NOT NULL,
    erstellt_am TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_aenderungen ON aenderungen (ticket_id);

CREATE TABLE IF NOT EXISTS gelesen (
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    gelesen_bis TEXT NOT NULL,
    PRIMARY KEY (nutzer_id, ticket_id)
);


-- Zwei-Faktor-Anmeldung. Eigene Tabellen: der vorherige Stand laeuft damit weiter.
CREATE TABLE IF NOT EXISTS zwei_faktor (
    nutzer_id INTEGER PRIMARY KEY REFERENCES nutzer(id),
    geheimnis TEXT NOT NULL,
    aktiv INTEGER NOT NULL DEFAULT 0 CHECK (aktiv IN (0, 1)),
    letzter_schritt INTEGER NOT NULL DEFAULT 0  -- jeder Code gilt nur einmal
);

CREATE TABLE IF NOT EXISTS ersatzcodes (
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    code_hash TEXT NOT NULL,
    PRIMARY KEY (nutzer_id, code_hash)
);

CREATE TABLE IF NOT EXISTS codeversuche (
    id INTEGER PRIMARY KEY,
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    zeitpunkt TEXT NOT NULL
);

-- Passwort stimmt, Code fehlt noch. Berechtigt zu nichts ausser zur Eingabe des Codes.
CREATE TABLE IF NOT EXISTS anmeldung_offen (
    token_hash TEXT PRIMARY KEY,
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    laeuft_ab_am TEXT NOT NULL
);

-- Browser, die sich schon einmal erfolgreich angemeldet haben
CREATE TABLE IF NOT EXISTS geraete (
    token_hash TEXT NOT NULL,
    nutzer_id INTEGER NOT NULL REFERENCES nutzer(id),
    gesehen_am TEXT NOT NULL,
    PRIMARY KEY (token_hash, nutzer_id)
);
