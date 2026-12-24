# Datenbank

SQLite im WAL-Modus, eine Datei im Docker-Volume `ittickets_daten`. Schema: [`schema.sql`](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/server/web/tickets/schema.sql).

Zeiten werden in UTC gespeichert und in Ortszeit angezeigt.

| Tabelle | Felder |
|---|---|
| nutzer | id, anmeldename (eindeutig), anzeigename, passwort_hash, rolle (nutzer/admin), aktiv, passwort_aendern, design, erstellt_am |
| sitzungen | token_hash, nutzer_id, csrf_token, meldung, erstellt_am, laeuft_ab_am |
| anmeldeversuche | id, anmeldename, ip, zeitpunkt |
| zwei_faktor | nutzer_id, geheimnis, aktiv, letzter_schritt |
| ersatzcodes | nutzer_id, code_hash |
| codeversuche | id, nutzer_id, zeitpunkt |
| anmeldung_offen | token_hash, nutzer_id, laeuft_ab_am |
| geraete | token_hash, nutzer_id, gesehen_am |
| kategorien | id, name (eindeutig), aktiv, reihenfolge |
| tickets | id (= Nummer), titel, beschreibung, kategorie_id, prioritaet, status, ersteller_id, erstellt_am, geaendert_am, bestaetigt_am |
| kommentare | id, ticket_id, autor_id, text, erstellt_am |
| interne_notizen | id, ticket_id, autor_id, text, erstellt_am |
| anhaenge | id, ticket_id, kommentar_id (leer = Beschreibung), dateiname, speichername (zufällig), typ, groesse, erstellt_am |
| aenderungen | id, ticket_id, nutzer_id, feld, alt, neu, erstellt_am |
| gelesen | nutzer_id, ticket_id, gelesen_bis |

- Interne Notizen liegen in einer eigenen Tabelle, damit Abfragen für Nutzer sie nicht versehentlich ausgeben.
- Eine interne Notiz ändert "Letzte Änderung" nicht und markiert das Ticket beim Nutzer nicht als ungelesen.
- Nutzer und Kategorien werden deaktiviert statt gelöscht. Alte Tickets bleiben vollständig.
- Bilder liegen als Dateien im Datenordner. Ausgeliefert werden sie nur nach Rechteprüfung.
