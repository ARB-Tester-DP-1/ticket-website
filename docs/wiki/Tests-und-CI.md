# Tests und CI

## Automatisch bei jedem Push

GitHub Actions ([`build.yml`](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/.github/workflows/build.yml)):

| Job | Prüft |
|---|---|
| Website (Tests) | pytest: Rechte, Sicherheit, Ablauf |
| Container (ARM64 wie auf dem Pi) | baut und startet alles mit Docker Compose, ruft die Seite über HTTPS auf, auch neben absichtlich langsamen Verbindungen, zerstört die Datenbank und prüft nach dem Wiederherstellen Tickets und Bilder |
| Projektseite (mkdocs --strict) | die Projektseite lässt sich bauen |
| Links in der Dokumentation | relative Links und Anker |
| Für den Pi freigeben | nur auf `main` und nur, wenn alles andere grün ist: setzt den Branch `pi` |

`pages.yml` und `wiki.yml` veröffentlichen die Doku von `main`. Sie werden übersprungen, solange Pages und Wiki im Repository ausgeschaltet sind.

## Lokal ausführen

```bash
cd server/web
pip install -r requirements-dev.txt
python -m pytest -q
```

## Was getestet wird

| Datei in `server/web/tests/` | Inhalt |
|---|---|
| `test_rechte.py` | jede Seite verlangt eine Anmeldung, Nutzer sehen nur eigene Tickets und Bilder, Notizen bleiben intern, Verwaltung nur für Admins |
| `test_sicherheit.py` | Sperre, Sitzungen, CSRF, XSS, SQL-Injection, Eingaben, Uploads |
| `test_zweifaktor.py` | Zwei-Faktor-Anmeldung, Ersatzcodes, verteilte Angriffe |
| `test_ablauf.py` | Ticket von der Meldung bis zur Bestätigung, Suche, Kategorien, Designs, Befehle, Sicherung |
| `test_notfall.py` | Wiederherstellen mit defekter Datenbank, Sicherung mit fehlender Bilddatei, jeweils in einem eigenen Prozess |

## Noch nicht automatisch getestet

- Aktualisierung mit Rückkehr zum alten Stand (von Hand simuliert)
- Firewall für das Gästenetz (von Hand simuliert)
- echter Raspberry Pi und echte FRITZ!Box
