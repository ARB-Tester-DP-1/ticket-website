# Installation auf dem Raspberry Pi

Danach läuft das Ticketsystem dauerhaft auf dem Pi und ist im Heimnetz unter `https://<IP-Adresse>:8443` erreichbar. Nur ausprobieren, ohne Pi: [LOKAL_TESTEN](LOKAL_TESTEN.md).

Nach außen ist nur Port **8443** auf der angegebenen IP-Adresse offen. Die Ports 53, 80 und 443 und damit Pi-hole bleiben unberührt.

## Installation

**Voraussetzungen:** Raspberry Pi mit 64-Bit-System, [Docker mit Compose](https://docs.docker.com/engine/install/debian/), Internetzugang für die Installation.

1. In der FRITZ!Box dem Pi eine feste IPv4-Adresse geben: Heimnetz > Netzwerk > Gerät bearbeiten > "Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen".
2. Projekt auf den Pi holen, am besten gleich mit automatischer Aktualisierung: [ANLEITUNG_AUTOUPDATE](ANLEITUNG_AUTOUPDATE.md), Schritte 1 bis 3.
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

   Beim ersten Mal ein eigenes Passwort wählen und die Zwei-Faktor-Anmeldung einrichten (Pflicht für Admins). Die Ersatzcodes sicher aufbewahren.

**Keine Portfreigabe** anlegen. Soll die Seite von außen erreichbar sein, zuerst [ANLEITUNG_INTERNET](ANLEITUNG_INTERNET.md) lesen.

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

## Danach

- [Automatische Aktualisierung](ANLEITUNG_AUTOUPDATE.md) einschalten
- [Tägliche Sicherung](wiki/Sicherung.md) einrichten
- [Zugang aus dem Internet](ANLEITUNG_INTERNET.md) (optional)
- [Gästenetz](ANLEITUNG_GAESTENETZ.md) anbinden (optional)
