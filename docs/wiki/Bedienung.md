# Bedienung

Kurz und zum Weitergeben: [Kurzanleitung für Nutzer](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_NUTZER.md).

## Rollen

| | Nutzer | Admin |
|---|---|---|
| Tickets erstellen | ja | ja |
| Tickets sehen | nur eigene | alle |
| Antworten, Bilder anhängen | bei eigenen | bei allen |
| Als erledigt bestätigen | bei eigenen | nur bei eigenen |
| Status, Priorität, Kategorie ändern | nein | ja |
| Interne Notizen | nein, auch nicht sichtbar | ja |
| Nutzer und Kategorien verwalten | nein | ja |

## Regeln

1. Der Nutzer wählt die Priorität beim Erstellen (Vorgabe: normal). Danach ändert sie nur der Admin.
2. Antwortet der Nutzer bei "wartet auf Rückmeldung", wechselt der Status auf "in Arbeit".
3. Setzt der Admin "erledigt", sieht der Nutzer "Als erledigt bestätigen" und "Problem besteht weiter" (Status wieder "offen").
4. Der Nutzer kann ein eigenes Ticket auch selbst als erledigt bestätigen.
5. Nach der Bestätigung kann der Nutzer nicht mehr antworten. Der Admin kann das Ticket wieder öffnen.
6. Startpasswörter erzeugt das System zufällig und zeigt sie einmal an. Das erste Admin-Konto entsteht per Befehl auf dem Pi.
7. Nach 5 Fehlversuchen ist die Anmeldung für dieses Konto von dieser IP-Adresse 15 Minuten gesperrt. Zusätzlich gilt eine Obergrenze je IP-Adresse. Nach 30 Fehlversuchen für ein Konto in 24 Stunden, egal von wo, kommt es nur noch in Browsern hinein, in denen es sich schon einmal angemeldet hat. Ein Gast kann den Admin also nicht von dessen eigenen Geräten aussperren, wohl aber bis zu 24 Stunden von einem **neuen** Browser.
8. Höchstens 5 Bilder je Beitrag (JPG, PNG, WebP), je bis 5 MB. Bildpunkte: JPG bis 120 Millionen; PNG, WebP und JPG mit mehreren Durchgängen ("progressiv") bis 25 Millionen.

## Design wählen

Unter "Mein Konto > Design" wählt jeder für sein eigenes Konto. Vorgabe ist Windows XP.

| Windows XP | Windows 95 |
|---|---|
| ![Windows XP](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/bilder/design-xp.png?raw=true) | ![Windows 95](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/bilder/design-win95.png?raw=true) |

| Verwaltung blau | Schlicht |
|---|---|
| ![Verwaltung blau](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/bilder/design-blau.png?raw=true) | ![Schlicht](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/bilder/design-schlicht.png?raw=true) |

## Am Handy

"Menü" öffnet die Navigation, die Tabelle wird zur Liste.

![Ticket am Handy](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/bilder/handy.png?raw=true)
