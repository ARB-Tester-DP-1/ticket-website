# Website

Web-Oberfläche des Ticketsystems. Code: [`server/web/`](https://github.com/ARB-Tester-DP-1/ticket-website/tree/main/server/web).

## Seiten

| Adresse | Inhalt | Zugriff |
|---|---|---|
| /anmelden | Anmeldung | alle |
| /passwort | Passwort ändern (Pflicht nach Startpasswort) | angemeldet |
| /anmelden/code | zweiter Schritt der Anmeldung | nach richtigem Passwort |
| /zwei-faktor | Zwei-Faktor-Anmeldung einrichten, entfernen, beides mit Passwort und Code | angemeldet |
| /design | Design wählen | angemeldet |
| /tickets | Meine Tickets bzw. Admin-Übersicht | Nutzer: eigene, Admin: alle |
| /tickets/neu | Titel, Beschreibung, Kategorie, Priorität, Bilder | angemeldet |
| /tickets/{nr} | Detail, Verlauf, Antwort | Ersteller, Admin |
| /anhaenge/{id} | Bild | Ersteller des Tickets, Admin |
| /admin/nutzer, /admin/nutzer/neu, /admin/nutzer/{id} | Anlegen, Startpasswort neu setzen, deaktivieren | Admin |
| /admin/kategorien | Anlegen, umbenennen, deaktivieren | Admin |

Fremde Tickets liefern "Nicht gefunden", damit ihre Existenz nicht erkennbar ist.

## Aufbau der Oberfläche

Vier Designs, jeder wählt unter "Mein Konto > Design" selbst: Windows XP (Vorgabe), Windows 95,
Verwaltung blau, Schlicht. Alle nutzen dasselbe HTML und dieselbe Grundlage (`basis.css`).

- Titelleiste, Menüzeile, links die Navigation, rechts der Inhalt, unten die Statusleiste.
- Alle Flächen einfarbig, ohne Farbverläufe und Schlagschatten.
- Die Navigation enthält Aktionen, Ticketlisten mit Zählern je Status und (nur Admin) die Verwaltung.
- Tabelle mit feinen Linien, Sortierung über die Spaltenköpfe.
- Detailseite als Maske mit Gruppenrahmen.
- Nur bedienbare Elemente: keine Fensterknöpfe, kein Startmenü.
- Am Handy öffnet "Menü" die Navigation, die Tabelle wird zur Liste, Schaltflächen sind mindestens 44 px hoch. Funktioniert ohne JavaScript; mit JavaScript werden Fotos über 5 MB vor dem Senden verkleinert.

## Bausteine

| Datei in `server/web/tickets/` | Aufgabe |
|---|---|
| `__init__.py` | `create_app()`, Fehlerseiten, Sicherheits-Header |
| `anmeldung.py` | Anmeldung, Sitzungen, CSRF, Sperre, Design |
| `zweifaktor.py` | Einmalcodes und Ersatzcodes |
| `ticketseiten.py` | Tickets; `_sichtbar()` legt fest, wer welche Tickets sieht |
| `admin.py` | Nutzer und Kategorien |
| `bilder.py` | Prüfung der Uploads |
| `befehle.py` | Befehle für Einrichtung und Sicherung |
| `regeln.py` | feste Werte und Prüfung der Eingaben |
| `static/design/` | je Design ein Ordner; neue Designs zusätzlich in `regeln.py` eintragen |

## Konfiguration (`.env`)

| Variable | Bedeutung |
|---|---|
| `TICKET_IP` | feste IPv4-Adresse des Pi im Heimnetz |
| `TICKET_ADRESSEN` | alle Adressen, unter denen die Seite aufgerufen wird |
| `TICKET_ZEITZONE` | Vorgabe `Europe/Berlin` |
| `TICKET_DOMAIN`, `COMPOSE_FILE` | nur mit [Zugang aus dem Internet](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_INTERNET.md) |
| `GAESTE_IP`, `COMPOSE_FILE` | nur mit [Gästenetz](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_GAESTENETZ.md) |

## Befehle

Auf dem Pi jeweils mit `docker compose exec app` davor:

| Befehl | Zweck |
|---|---|
| `flask admin-anlegen NAME [ANZEIGENAME]` | Admin-Konto mit zufälligem Startpasswort |
| `flask passwort-zuruecksetzen NAME` | neues Startpasswort, hebt auch die Sperre auf. **Ein deaktiviertes Konto wird dabei wieder aktiv**, die Ausgabe weist darauf hin |
| `flask zwei-faktor-entfernen NAME` | für einen Admin ohne Handy und Ersatzcodes |
| `flask testdaten` | Beispiele, nur in leerer Datenbank |

Sichern und Wiederherstellen laufen über die Skripte in `betrieb/`, siehe [Sicherung](Sicherung.md).
