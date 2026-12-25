# Fehlersuche

Zuerst auf dem Pi im Projektordner:

```bash
docker compose ps
docker compose logs --tail 50
```

| Problem | Ursache und Lösung |
|---|---|
| `caddy` meldet "cannot assign requested address" | `TICKET_IP` in `.env` ist nicht die Adresse des Pi. Prüfen mit `ip -4 addr` |
| "port is already allocated" | Port 8443 ist belegt. Prüfen mit `sudo ss -ltnp \| grep 8443` |
| "Bitte .env anlegen" | `cp .env.example .env` und anpassen |
| Browser warnt vor dem Zertifikat | normal bei der lokalen CA, siehe [Installation](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG.md#zertifikat) |
| Zertifikatsfehler trotz installiertem Stammzertifikat | die aufgerufene Adresse fehlt in `TICKET_ADRESSEN` |
| "database disk image is malformed", "file is not a database" | Datenbank beschädigt: letzte [Sicherung](Sicherung.md) einspielen |
| "Warnung: Die Bilddatei … fehlt" | nur dieses Bild ist verloren, die Sicherung ist sonst vollständig. In einer älteren Sicherung kann es noch enthalten sein |
| "Zu viele Fehlversuche" | 15 Minuten warten. An einem neuen Browser kann die Sperre bis zu 24 Stunden dauern: ein schon benutztes Gerät nehmen oder das Passwort zurücksetzen, das hebt sie auf |
| Admin-Passwort vergessen | `docker compose exec app flask passwort-zuruecksetzen NAME` |
| Handy mit Authenticator verloren | mit Ersatzcode anmelden. Nutzer: der Admin entfernt sie unter "Nutzer". Admin: `docker compose exec app flask zwei-faktor-entfernen NAME` |
| "Der Code ist falsch oder abgelaufen" | Uhrzeit von Handy und Pi prüfen (`timedatectl`), sie dürfen höchstens 30 Sekunden abweichen |
| "Error getting validation data" | Let's Encrypt erreicht Port 443 nicht, Portfreigabe prüfen: [Zugang aus dem Internet](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_INTERNET.md#wenn-es-nicht-klappt) |
| Seite von außen nicht erreichbar | [Zugang aus dem Internet](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_INTERNET.md#wenn-es-nicht-klappt) |
| Gästenetz nach einem Neustart getrennt | vermutlich ist die Firewall nicht gestartet: `systemctl status ittickets-gaestenetz`, Fehler in `/etc/ittickets-gaestenetz.nft` beheben, dann `sudo systemctl start ittickets-gaeste-verbindung` |
| Gast erreicht die Seite nicht | [Gästenetz](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_GAESTENETZ.md), Schritte 4 und 5 |

## Aktualisierung

```bash
systemctl list-timers ittickets-update
journalctl -u ittickets-update -n 50
```

| Meldung | Lösung |
|---|---|
| "von Hand geändert, es wird nichts aktualisiert" | `git status` zeigt die Dateien, `git restore DATEI` verwirft die Änderung |
| "ist bereits gescheitert" | der Stand ließ sich bauen, startete aber nicht: auf GitHub beheben, der nächste Stand wird wieder versucht. Gleicher Stand: `betrieb/aktualisieren.sh --erneut` |
| "Bauen gescheitert" | meist fehlt kurz das Netz, der nächste Lauf versucht es erneut. Bleibt es dabei: Ausgabe von `docker compose build` ansehen |
| "Die letzte Aktualisierung wurde unterbrochen" | nichts zu tun, der Lauf holt sie nach |
| "couldn't find remote ref" | `pi` gibt es erst nach dem ersten erfolgreichen Lauf auf `main` |
| "Permission denied (publickey)" | Deploy-Key auf GitHub prüfen |
