# Automatische Aktualisierung des Pi

```
dev  ──Pull Request──>  main  ──Prüfungen bestanden──>  pi  <──fragt alle 10 Minuten ab──  Raspberry Pi
```

- **dev:** Entwicklung. Jeder Push wird getestet, der Pi bemerkt davon nichts.
- **main:** geprüfte Fassung. Bestehen hier alle Prüfungen, setzt GitHub den Branch `pi` auf diesen Stand.
- **pi:** wird nur von GitHub Actions gesetzt, nie von Hand.

Der Pi holt sich den Stand selbst ab. GitHub braucht keinen Zugang zum Heimnetz, eine Portfreigabe ist nicht nötig. Der Pi verbindet sich dafür mit GitHub, Docker Hub und PyPI.

Einmal pro Woche erneuert der Pi außerdem die Basis-Images (Python, Caddy), damit Sicherheitsupdates auch ohne Änderung am Projekt ankommen. Neue Versionen der Python-Pakete meldet Dependabot als Pull Request nach `dev`.

Bei jeder Aktualisierung werden zuerst die Daten nach `sicherungen/vor-update/` gesichert. Startet der neue Stand nicht, läuft danach wieder der bisherige, und dieser Stand wird nicht erneut versucht.

## Einrichtung

Voraussetzung: Auf `main` ist mindestens ein Lauf erfolgreich gewesen, der Branch `pi` existiert also.

1. Auf dem Pi einen Schlüssel nur für dieses Repository erzeugen:

   ```sh
   ssh-keygen -t ed25519 -N "" -C "pi-ittickets" -f ~/.ssh/ittickets
   cat ~/.ssh/ittickets.pub
   ```

2. Die ausgegebene Zeile auf GitHub eintragen: Repository > Settings > Deploy keys > Add deploy key. **"Allow write access" nicht ankreuzen.**

3. Repository holen:

   ```sh
   git clone -b pi -c core.sshCommand="ssh -i ~/.ssh/ittickets -o IdentitiesOnly=yes" \
     git@github.com:ARB-Tester-DP-1/ticket-website.git ~/ticket-website
   cd ~/ticket-website
   ```

   Beim ersten Mal fragt SSH nach dem Fingerabdruck von GitHub. Er muss mit der [Liste von GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) übereinstimmen.

4. [Installation](ANLEITUNG.md) ab Schritt 3 (`.env`, Start, Admin-Konto).

5. Automatik einschalten:

   ```sh
   betrieb/autoupdate-einrichten.sh
   ```

## Bedienung

| Aufgabe | Befehl |
|---|---|
| Sofort aktualisieren | `sudo systemctl start ittickets-update` |
| Verlauf ansehen | `journalctl -u ittickets-update -n 50` |
| Gescheiterten Stand erneut versuchen | `betrieb/aktualisieren.sh --erneut` |
| Automatik anhalten | `sudo systemctl disable --now ittickets-update.timer` |

Eigene Einstellungen gehören nur in `.env`. Sind andere Dateien im Projektordner geändert, wird nicht aktualisiert.

## Sicherheit

Was auf `main` landet und die Prüfungen besteht, läuft kurz darauf auf dem Pi. Schreibrechte am Repository deshalb nur an Personen geben, denen man den Pi anvertrauen würde, und das GitHub-Konto mit Zwei-Faktor-Anmeldung schützen. Der Schlüssel auf dem Pi kann nur dieses eine Repository lesen.
