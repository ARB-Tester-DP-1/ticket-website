# Tests und CI

## Automatisch bei jedem Push

GitHub Actions ([`build.yml`](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/.github/workflows/build.yml)):

| Job | Prüft |
|---|---|
| Website (Tests) | pytest: Rechte, Sicherheit, Ablauf, Skripte in `betrieb/` |
| Container (ARM64 wie auf dem Pi) | baut und startet alles mit Docker Compose, vergleicht die Python-Pakete mit der festgelegten Liste, ruft die Seite über HTTPS auf, auch neben absichtlich langsamen Verbindungen, misst den Arbeitsspeicher beim Umwandeln von Bildern, zerstört die Datenbank und prüft nach dem Wiederherstellen Tickets und Bilder. Außerdem die Dienste für das Gästenetz mit echtem systemd, NetworkManager und nftables: ohne Firewall keine Verbindung |
| Projektseite (mkdocs --strict) | die Projektseite lässt sich bauen |
| Links in der Dokumentation | relative Links und Anker |
| Für den Pi freigeben | nur auf `main` und nur, wenn alles andere grün ist: setzt den Branch `pi` |

`pages.yml` und `wiki.yml` veröffentlichen die Doku von `main`. Sie werden übersprungen, solange Pages und Wiki im Repository ausgeschaltet sind.

## Lokal ausführen

```bash
cd server/web
pip install -r requirements-dev.txt
python -m pytest -q
python -m pytest -q ../../betrieb/tests   # Linux
```

## Was getestet wird

| Datei in `server/web/tests/` | Inhalt |
|---|---|
| `test_rechte.py` | jede Seite verlangt eine Anmeldung, Nutzer sehen nur eigene Tickets und Bilder, Notizen bleiben intern, Verwaltung nur für Admins |
| `test_sicherheit.py` | Sperre, Sitzungen, CSRF, XSS, SQL-Injection, Eingaben, Uploads |
| `test_zweifaktor.py` | Zwei-Faktor-Anmeldung, Ersatzcodes, verteilte Angriffe |
| `test_ablauf.py` | Ticket von der Meldung bis zur Bestätigung, Suche, Kategorien, Designs, Befehle, Sicherung |
| `test_gleichzeitig.py` | zwei Admins entmachten sich gleichzeitig, neues Passwort während einer laufenden Anmeldung |
| `test_notfall.py` | Wiederherstellen mit defekter Datenbank, Sicherung mit fehlender Bilddatei, jeweils in einem eigenen Prozess |
| `test_speicher.py` | Arbeitsspeicher beim Umwandeln großer Bilder, in einem eigenen Prozess gemessen |

`betrieb/tests/test_betrieb.py` führt `aktualisieren.sh` und `wiederherstellen.sh` mit einem echten Git-Repository und Attrappen für `docker` und `curl` aus: normaler Lauf, Abbruch mit `kill -9` beim Bauen, Starten und Zurückkehren, Baufehler, Startfehler, Sperre während der Wiederherstellung.

## Noch nicht automatisch getestet

- Aktualisierung mit echtem Docker auf dem Pi (die Skripte laufen in der CI mit Attrappen)
- Filterregeln der Firewall für das Gästenetz (von Hand simuliert)
- echter Raspberry Pi und echte FRITZ!Box
