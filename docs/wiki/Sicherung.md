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
Nicht enthalten sind `.env` und das Stammzertifikat. Letzteres wird bei einer Neuinstallation neu erzeugt.

## Wiederherstellen

```sh
betrieb/wiederherstellen.sh sicherungen/tickets-JJJJMMTT-HHMMSS.tar.gz
```

Die Sicherung wird vorher geprüft. Der bisherige Stand bleibt im Datenvolume im Ordner `vorher-…` erhalten. Das klappt auch, wenn die bisherige Datenbank beschädigt ist. Fehlten Bilder schon beim Sichern, steht das als Hinweis in der Ausgabe.

## Vor jeder Aktualisierung

Die automatische Aktualisierung sichert vor dem Start des neuen Stands selbst nach `sicherungen/vor-update/`, ebenfalls mit höchstens 30 Dateien.
