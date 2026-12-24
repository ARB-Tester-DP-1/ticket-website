# Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| Passwörter | nur als Argon2id-Hash; keine Standardpasswörter, zufälliges Startpasswort muss geändert werden |
| Rechte | werden bei jeder Anfrage auf dem Server geprüft; ohne ausdrückliche Freigabe ist jede Seite gesperrt; fremde Tickets liefern "Nicht gefunden" |
| Sperre | 5 Fehlversuche je Konto und IP-Adresse, 20 je IP-Adresse, jeweils innerhalb von 15 Minuten |
| Sitzung | Cookie HttpOnly, SameSite, Secure; in der Datenbank nur als Hash; endet nach 14 Tagen, ein Passwortwechsel meldet andere Geräte ab |
| CSRF | Token in jedem Formular, zusätzlich Prüfung der Herkunft |
| XSS | automatisches Maskieren, strenge Content Security Policy |
| SQL-Injection | nur Abfragen mit Platzhaltern |
| Uploads | nur JPG, PNG und WebP bis 5 MB; Inhalt wird geprüft und neu gespeichert, Standortdaten entfallen |
| Container | ohne Root, Dateisystem schreibgeschützt; `app` ohne Internetzugang |
| Netz | nur Port 8443 an einer festen Adresse; Gäste erreichen über die Firewall nichts anderes |

## Zu beachten

- **Schreibrechte auf GitHub:** Was auf `main` landet und die Prüfungen besteht, läuft kurz darauf auf dem Pi. Das GitHub-Konto mit Zwei-Faktor-Anmeldung schützen.
- **Deploy-Key:** Der Schlüssel auf dem Pi darf nur lesen und gilt nur für dieses Repository.
- **Stammzertifikat:** Wer es installiert, vertraut der CA auf dem Pi. Ihr Schlüssel liegt im Volume `ittickets_caddy`.
- **Sicherungen** sind nicht verschlüsselt und enthalten alle Tickets und Passwort-Hashes.
- **HSTS** ist aus, weil sich die Zertifikatswarnung der lokalen CA sonst nicht bestätigen ließe.
