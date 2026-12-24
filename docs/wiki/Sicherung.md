# Sicherung

```sh
betrieb/sicherung.sh
```

Schreibt Datenbank und Bilder im laufenden Betrieb nach `sicherungen/` und behält die letzten 30 Dateien. Ein anderer Zielordner, etwa ein USB-Stick oder ein eingebundenes NAS, lässt sich angeben: `betrieb/sicherung.sh /mnt/nas/tickets`.

Täglich um 3:17 Uhr mit `crontab -e` (Pfad anpassen):

```
17 3 * * * /home/pi/ticket-website/betrieb/sicherung.sh /mnt/nas/tickets
```

Fehlt eine Bilddatei, nennt die Sicherung sie als Warnung und lässt sie aus. Alles andere ist gesichert.

## Aufbewahren

SD-Karten fallen aus: Sicherungen deshalb auch außerhalb des Pi aufbewahren. Sie enthalten alle Tickets und sind nicht verschlüsselt.

Nicht enthalten sind diese Dateien auf dem Pi. Die mit "aufheben" einmal kopieren und wie die Sicherungen sicher verwahren, sie enthalten Zugangsdaten:

| Was | Wo | Nach einem Kartenausfall |
|---|---|---|
| Einstellungen | `.env` im Projektordner | aufheben |
| Zugang zu DuckDNS | `~/.duckdns` | aufheben, oder Token auf duckdns.org neu abrufen |
| Cronjobs (Sicherung, DuckDNS) | `crontab -l` | Ausgabe aufheben |
| Firewall für das Gästenetz | `/etc/ittickets-gaestenetz.nft` | aufheben, oder neu [einrichten](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_GAESTENETZ.md) |
| Verbindung zum Gästenetz | NetworkManager, Verbindung `gaeste` | neu einrichten, WLAN-Passwort bereithalten |
| Einstellung für das Gästenetz | `/etc/sysctl.d/60-ittickets.conf` | neu einrichten |
| Dienste und Timer | `/etc/systemd/system/ittickets-*` | neu einrichten |
| Deploy-Key | `~/.ssh/ittickets` | neu erzeugen, den alten auf GitHub löschen |
| Stammzertifikat | Docker-Volume `ittickets_caddy` | wird neu erzeugt und muss auf den Geräten neu installiert werden |

## Wiederherstellen

```sh
betrieb/wiederherstellen.sh sicherungen/tickets-JJJJMMTT-HHMMSS.tar.gz
```

Die Sicherung wird vorher geprüft. Der bisherige Stand bleibt im Datenvolume im Ordner `vorher-…` erhalten. Das klappt auch, wenn die bisherige Datenbank beschädigt ist. Fehlten Bilder schon beim Sichern, steht das als Hinweis in der Ausgabe.

## SD-Karte ausgefallen

1. Neue Karte mit Raspberry Pi OS (64 Bit) beschreiben, dem Pi dieselbe IP-Adresse geben und Docker [installieren](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG.md).
2. Neuen Deploy-Key erzeugen, auf GitHub eintragen, den alten dort löschen und das Repository holen: [Automatische Aktualisierung](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_AUTOUPDATE.md), Schritte 1 bis 3.
3. Die aufgehobene `.env` in den Projektordner legen. Mit Gästenetz darin die Zeilen `GAESTE_IP` und `COMPOSE_FILE` zunächst mit `#` ausschalten.
4. Starten und die letzte Sicherung einspielen. Ein Admin-Konto vorher anzulegen ist nicht nötig, die Konten sind Teil der Sicherung:

   ```sh
   docker compose up -d --build
   betrieb/wiederherstellen.sh /pfad/zur/tickets-JJJJMMTT-HHMMSS.tar.gz
   ```

5. Anmelden und nachsehen, ob Tickets und Bilder da sind. Alle Geräte müssen sich neu anmelden.
6. `betrieb/autoupdate-einrichten.sh` aufrufen.
7. Cronjobs mit `crontab -e` wieder eintragen, `~/.duckdns` zurücklegen (`chmod 600 ~/.duckdns`).
8. Falls genutzt: [Gästenetz](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_GAESTENETZ.md) neu einrichten.
9. Das neue Stammzertifikat auf den Geräten installieren, das alte dort entfernen.

Dieser Ablauf ist noch nicht auf einer leeren Karte durchgespielt.

## Vor jeder Aktualisierung

Die automatische Aktualisierung sichert vor dem Start des neuen Stands selbst nach `sicherungen/vor-update/`, ebenfalls mit höchstens 30 Dateien.
