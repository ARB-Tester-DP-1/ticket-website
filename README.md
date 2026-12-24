# IT-Tickets

Ticketsystem für das Heimnetz: Familie und Gäste melden IT-Probleme, der Admin bearbeitet sie.
Läuft mit Docker Compose auf einem Raspberry Pi, speichert in SQLite und braucht im Betrieb keine externen Dienste.

## Warum dieser Aufbau

- **Flask und Jinja:** wenig Code, fertige HTML-Seiten vom Server, kein Build-Schritt, automatischer Schutz vor XSS.
- **SQLite:** eine Datei statt eines eigenen Datenbankdienstes.
- **Caddy:** HTTPS mit eigener lokaler Zertifizierungsstelle, Zertifikate erneuern sich selbst.

Nach außen ist nur Port **8443** auf der angegebenen IP-Adresse offen. Die Ports 53, 80 und 443 und damit Pi-hole bleiben unberührt.
Der Container mit der Anwendung hat keinen Zugang zum Internet oder Heimnetz.

## Installation

Voraussetzungen: Raspberry Pi mit 64-Bit-System, [Docker mit Compose](https://docs.docker.com/engine/install/debian/), Internetzugang für die Installation.

1. In der FRITZ!Box dem Pi eine feste IPv4-Adresse geben: Heimnetz > Netzwerk > Gerät bearbeiten > "Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen".
2. Projekt auf den Pi holen, am besten gleich mit automatischer Aktualisierung: [docs/autoupdate.md](docs/autoupdate.md), Schritte 1 bis 3.
3. Einstellungen anlegen und die IP-Adresse des Pi eintragen (`TICKET_IP` und `TICKET_ADRESSEN`):

   ```sh
   cp .env.example .env
   nano .env
   ```

4. Prüfen, dass Port 8443 frei ist. Die Ausgabe muss leer sein:

   ```sh
   sudo ss -ltnp | grep ':8443'
   ```

5. Bauen und starten:

   ```sh
   docker compose up -d --build
   ```

6. Admin-Konto anlegen. Es gibt kein Standardkonto, das Startpasswort ist zufällig:

   ```sh
   docker compose exec app flask admin-anlegen meinname "Mein Name"
   ```

7. `https://<IP-Adresse>:8443` öffnen und anmelden. Weitere Nutzer unter "Nutzer anlegen" einrichten.

**Keine Portfreigabe** in der FRITZ!Box für Port 8443 anlegen.

### Zertifikat

Beim ersten Aufruf warnt der Browser, weil er die lokale Zertifizierungsstelle nicht kennt. Auf eigenen Geräten lässt sich das Stammzertifikat installieren, dann entfällt die Warnung:

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ticket-stammzertifikat.crt
```

- **Windows:** Datei öffnen > Zertifikat installieren > Speicher "Vertrauenswürdige Stammzertifizierungsstellen".
- **iPhone/iPad:** Datei öffnen, Profil unter Einstellungen installieren, danach unter Allgemein > Info > Zertifikatsvertrauenseinstellungen aktivieren.
- **Android:** Einstellungen, nach "CA-Zertifikat" suchen und installieren.
- **Firefox** führt teils eine eigene Liste: Einstellungen > Zertifikate anzeigen > Zertifizierungsstellen > Importieren.

Wer das Stammzertifikat installiert, vertraut dieser Zertifizierungsstelle. Ihr geheimer Schlüssel liegt im Docker-Volume `ittickets_caddy` auf dem Pi.

### Testdaten

Nur in einer leeren Installation, also vor Schritt 6:

```sh
docker compose exec app flask testdaten
```

Legt vier Konten mit zufälligen Startpasswörtern und sieben Tickets an. Vor dem echten Betrieb alles löschen (**entfernt sämtliche Daten und das Stammzertifikat**) und neu starten:

```sh
docker compose down -v
docker compose up -d
```

## Sicherung

```sh
betrieb/sicherung.sh
```

Schreibt Datenbank und Bilder im laufenden Betrieb nach `sicherungen/` und behält die letzten 30 Dateien. Ein anderer Zielordner, etwa ein USB-Stick oder ein eingebundenes NAS, lässt sich angeben: `betrieb/sicherung.sh /mnt/nas/tickets`.

Täglich um 3:17 Uhr mit `crontab -e` (Pfad anpassen):

```
17 3 * * * /home/pi/ticket-website/betrieb/sicherung.sh /mnt/nas/tickets
```

SD-Karten fallen aus: Sicherungen deshalb auch außerhalb des Pi aufbewahren. Sie enthalten alle Tickets und sind nicht verschlüsselt.
Nicht enthalten sind `.env` und das Stammzertifikat. Letzteres wird bei einer Neuinstallation neu erzeugt.

**Wiederherstellen:**

```sh
betrieb/wiederherstellen.sh sicherungen/tickets-JJJJMMTT-HHMMSS.tar.gz
```

Die Sicherung wird vorher geprüft. Der bisherige Stand bleibt im Datenvolume im Ordner `vorher-…` erhalten.

## Betrieb

| Aufgabe | Befehl |
|---|---|
| Status | `docker compose ps` |
| Protokoll | `docker compose logs --tail 50` |
| Passwort des Admins vergessen | `docker compose exec app flask passwort-zuruecksetzen NAME` |
| Aktualisieren | automatisch, siehe [docs/autoupdate.md](docs/autoupdate.md), oder von Hand mit `betrieb/aktualisieren.sh` |
| Basis-Images erneuern (Sicherheitsupdates) | `docker compose build --pull && docker compose pull caddy && docker compose up -d` |

Startet `caddy` mit "cannot assign requested address" nicht, stimmt `TICKET_IP` nicht mit der Adresse des Pi überein (`ip -4 addr`).

Gästenetz: siehe [docs/gaestenetz.md](docs/gaestenetz.md). Datenmodell und Regeln: siehe [docs/entwurf.md](docs/entwurf.md).

## Entwicklung

Entwickelt wird auf `dev`. Von dort geht es per Pull Request nach `main` und dann automatisch auf den Pi.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
TICKETS_SICHERE_COOKIES=0 flask --app tickets run --debug   # http://127.0.0.1:5000
```

| Ort | Inhalt |
|---|---|
| `tickets/anmeldung.py` | Anmeldung, Sitzungen, CSRF, Sperre, Design |
| `tickets/ticketseiten.py` | Tickets; `_sichtbar()` legt fest, wer welche Tickets sieht |
| `tickets/admin.py` | Nutzer und Kategorien |
| `tickets/bilder.py` | Prüfung der Uploads |
| `tickets/befehle.py` | Befehle für Einrichtung und Sicherung |
| `tickets/static/design/` | je Design ein Ordner; neue Designs zusätzlich in `regeln.py` eintragen |
| `tests/test_rechte.py` | Tests für die Rechte |
