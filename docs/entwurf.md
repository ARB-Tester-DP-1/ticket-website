# Datenmodell, Seiten und Regeln

## Technik

| Teil | Wahl | Grund |
|---|---|---|
| Anwendung | Python, Flask, Jinja | Wenig Code, HTML kommt fertig vom Server, kein Build-Schritt, automatisches Escaping gegen XSS |
| Datenbank | SQLite (WAL), Modul `sqlite3` | Eine Datei, kein eigener Dienst, einfaches Backup |
| Passwörter | Argon2id (`argon2-cffi`) | Aktueller Standard |
| Bilder | Pillow | Prüft den Inhalt, speichert das Bild neu und entfernt dabei Standortdaten |
| HTTPS | Caddy mit eigener lokaler CA | Zertifikate werden automatisch erneuert, kein externer Dienst |

Zwei Container: `caddy` und `app`. Nur Caddy veröffentlicht einen Port. Vorgabe ist 8443/TCP,
gebunden an eine feste IP des Pi. Die Ports 53, 80 und 443 bleiben unberührt, Pi-hole ebenso.

## Datenmodell

Zeiten werden in UTC gespeichert und in Ortszeit angezeigt.

| Tabelle | Felder |
|---|---|
| nutzer | id, anmeldename (eindeutig), anzeigename, passwort_hash, rolle (nutzer/admin), aktiv, passwort_aendern, design, erstellt_am |
| sitzungen | token_hash, nutzer_id, csrf_token, meldung, erstellt_am, laeuft_ab_am |
| anmeldeversuche | id, anmeldename, ip, zeitpunkt |
| kategorien | id, name (eindeutig), aktiv, reihenfolge |
| tickets | id (= Nummer), titel, beschreibung, kategorie_id, prioritaet, status, ersteller_id, erstellt_am, geaendert_am, bestaetigt_am |
| kommentare | id, ticket_id, autor_id, text, erstellt_am |
| interne_notizen | id, ticket_id, autor_id, text, erstellt_am |
| anhaenge | id, ticket_id, kommentar_id (leer = Beschreibung), dateiname, speichername (zufällig), typ, groesse, erstellt_am |
| aenderungen | id, ticket_id, nutzer_id, feld, alt, neu, erstellt_am |
| gelesen | nutzer_id, ticket_id, gelesen_bis |

- Interne Notizen liegen in einer eigenen Tabelle, damit Abfragen für Nutzer sie nicht versehentlich ausgeben.
- Eine interne Notiz ändert "Letzte Änderung" nicht und markiert das Ticket beim Nutzer nicht als ungelesen.
- Nutzer und Kategorien werden deaktiviert statt gelöscht. Alte Tickets bleiben vollständig.
- Bilder liegen als Dateien im Datenordner. Ausgeliefert werden sie nur nach Rechteprüfung.

## Seiten

| Adresse | Inhalt | Zugriff |
|---|---|---|
| /anmelden | Anmeldung | alle |
| /passwort | Passwort ändern (Pflicht nach Startpasswort) | angemeldet |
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

## Regeln

1. Der Nutzer wählt die Priorität beim Erstellen (Vorgabe: normal). Danach ändert sie nur der Admin.
2. Antwortet der Nutzer bei "wartet auf Rückmeldung", wechselt der Status auf "in Arbeit".
3. Setzt der Admin "erledigt", sieht der Nutzer "Als erledigt bestätigen" und "Problem besteht weiter" (Status wieder "offen").
4. Der Nutzer kann ein eigenes Ticket auch selbst als erledigt bestätigen.
5. Nach der Bestätigung kann der Nutzer nicht mehr antworten. Der Admin kann das Ticket wieder öffnen.
6. Startpasswörter erzeugt das System zufällig und zeigt sie einmal an. Das erste Admin-Konto entsteht per Befehl auf dem Pi.
7. Nach 5 Fehlversuchen ist die Anmeldung für dieses Konto von dieser IP-Adresse 15 Minuten gesperrt. So kann ein Gast den Admin nicht aussperren. Zusätzlich gilt eine Obergrenze je IP-Adresse.
8. Höchstens 5 Bilder je Beitrag (JPG, PNG, WebP), je bis 5 MB.

## Gästenetz

Siehe [gaestenetz.md](gaestenetz.md). HSTS bleibt aus, weil sich die Zertifikatswarnung der lokalen CA sonst nicht bestätigen ließe.
