# Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| Passwörter | nur als Argon2id-Hash; keine Standardpasswörter, zufälliges Startpasswort muss geändert werden |
| Rechte | werden bei jeder Anfrage auf dem Server geprüft; ohne ausdrückliche Freigabe ist jede Seite gesperrt; fremde Tickets liefern "Nicht gefunden" |
| Zwei-Faktor | Einmalcodes per App (TOTP), Pflicht für Admins, freiwillig für Nutzer; Ein- und Ausschalten nur mit Passwort; jeder Code gilt einmal; 8 Ersatzcodes; nach 10 falschen Codes 24 Stunden gesperrt |
| Sperre | 5 Fehlversuche je Konto und IP-Adresse und 20 je IP-Adresse in 15 Minuten; 30 je Konto über alle Adressen in 24 Stunden, davon ausgenommen sind Browser, die sich schon einmal angemeldet haben |
| Langsame Verbindungen | Caddy nimmt Anfragen bis 64 KB erst vollständig an, bevor die Anwendung sie bekommt; ohne Anmeldung sind höchstens 16 KB erlaubt |
| Sitzung | Cookie HttpOnly, SameSite, Secure; in der Datenbank nur als Hash; endet nach 14 Tagen, ein Passwortwechsel meldet andere Geräte ab |
| CSRF | Token in jedem Formular, zusätzlich Prüfung der Herkunft |
| XSS | automatisches Maskieren, strenge Content Security Policy |
| SQL-Injection | nur Abfragen mit Platzhaltern |
| Uploads | nur JPG, PNG und WebP bis 5 MB; Inhalt wird geprüft und neu gespeichert, Standortdaten entfallen |
| Arbeitsspeicher | Bilder mit zu vielen Bildpunkten werden abgelehnt; `app` darf höchstens 640 MB belegen, bei mehr startet nur die Anwendung neu |
| Container | ohne Root, Dateisystem schreibgeschützt; `app` ohne Internetzugang |
| Aktualisierung | Basis-Images werden wöchentlich erneuert, Python-Pakete sind mit Prüfsummen festgelegt, neue Versionen meldet Dependabot |
| Suchmaschinen | per `X-Robots-Tag` ausgeschlossen |
| Netz | nur Port 8443 an einer festen Adresse; Gäste erreichen über die Firewall nichts anderes |

## Zu beachten

- **Schreibrechte auf GitHub:** Was auf `main` landet und die Prüfungen besteht, läuft kurz darauf auf dem Pi. Das GitHub-Konto mit Zwei-Faktor-Anmeldung schützen.
- **Deploy-Key:** Der Schlüssel auf dem Pi darf nur lesen und gilt nur für dieses Repository.
- **Stammzertifikat:** Wer es installiert, vertraut der CA auf dem Pi. Ihr Schlüssel liegt im Volume `ittickets_caddy`.
- **Sicherungen** sind nicht verschlüsselt und enthalten alle Tickets, Passwort-Hashes und die Schlüssel der Zwei-Faktor-Anmeldung.
- **Internet:** Mit Portfreigabe ist die Anmeldeseite für jeden sichtbar. Eine Lücke im System wäre dann von außen ausnutzbar, und der Pi steht im Heimnetz.
- **HSTS** gilt nur für die öffentliche Adresse. Im Heimnetz ist es aus, weil sich die Zertifikatswarnung der lokalen CA sonst nicht bestätigen ließe.
