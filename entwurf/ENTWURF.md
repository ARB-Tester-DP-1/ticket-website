# Entwurf Ticketsystem

Stand: zur Freigabe. Die HTML-Dateien in diesem Ordner sind statische Muster ohne Funktion.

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
| nutzer | id, anmeldename (eindeutig), anzeigename, passwort_hash, rolle (nutzer/admin), aktiv, passwort_aendern, erstellt_am |
| sitzungen | token_hash, nutzer_id, csrf_token, erstellt_am, laeuft_ab_am |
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
| /tickets | Meine Tickets bzw. Admin-Übersicht | Nutzer: eigene, Admin: alle |
| /tickets/neu | Titel, Beschreibung, Kategorie, Priorität, Bilder | angemeldet |
| /tickets/{nr} | Detail, Verlauf, Antwort | Ersteller, Admin |
| /anhaenge/{id} | Bild | Ersteller des Tickets, Admin |
| /admin/nutzer | Anlegen, Startpasswort neu setzen, deaktivieren | Admin |
| /admin/kategorien | Anlegen, umbenennen, deaktivieren | Admin |

Fremde Tickets liefern "Nicht gefunden", damit ihre Existenz nicht erkennbar ist.

## Aufbau der Oberfläche

Vorbild: Windows XP, Aufteilung wie im Explorer. Zur Wahl steht auch die frühere Windows-95-Fassung.
Beide nutzen dasselbe HTML; nur der Ordner mit CSS und Symbolen unterscheidet sich (`xp/`, `win95/`).

- Blaue Titelleiste, beige Flächen, links der blaue Aufgabenbereich mit Kästen, rechts der Inhalt, unten die Statusleiste.
- Alle Flächen einfarbig, ohne Farbverläufe und Schlagschatten.
- Der Aufgabenbereich enthält Aktionen, Ticketlisten mit Zählern je Status und (nur Admin) die Verwaltung.
- Tabelle mit feinen Linien, Sortierung über die Spaltenköpfe.
- Detailseite als Maske mit Gruppenrahmen.
- Nur bedienbare Elemente: keine Fensterknöpfe, kein Startmenü.
- Am Handy öffnet "Menü" den Aufgabenbereich, die Tabelle wird zur Liste, Schaltflächen sind mindestens 44 px hoch. Funktioniert ohne JavaScript.

## Regeln

1. Der Nutzer wählt die Priorität beim Erstellen (Vorgabe: normal). Danach ändert sie nur der Admin.
2. Antwortet der Nutzer bei "wartet auf Rückmeldung", wechselt der Status auf "in Arbeit".
3. Setzt der Admin "erledigt", sieht der Nutzer "Als erledigt bestätigen" und "Problem besteht weiter" (Status wieder "offen").
4. Der Nutzer kann ein eigenes Ticket auch selbst als erledigt bestätigen.
5. Nach der Bestätigung kann der Nutzer nicht mehr antworten. Der Admin kann das Ticket wieder öffnen.
6. Startpasswörter erzeugt das System zufällig und zeigt sie einmal an. Das erste Admin-Konto entsteht per Befehl auf dem Pi.
7. Nach 5 Fehlversuchen ist die Anmeldung für dieses Konto von dieser IP-Adresse 15 Minuten gesperrt. So kann ein Gast den Admin nicht aussperren. Zusätzlich gilt eine Obergrenze je IP-Adresse.
8. Höchstens 5 Bilder je Beitrag (JPG, PNG, WebP), je bis 5 MB.

## Gästenetz mit FRITZ!Box

Das Gästenetz der FRITZ!Box ist vom Heimnetz getrennt und erlaubt keine Ausnahme für einzelne Geräte.
Vorgesehen ist deshalb ein zweiter Netzanschluss des Pi im Gästenetz:

- Heimnetz über LAN-Kabel, Gästenetz über das WLAN des Pi oder einen USB-LAN-Adapter an LAN 4 (als Gastzugang eingestellt).
- Caddy lauscht zusätzlich auf der Gäste-IP des Pi, nur 8443/TCP.
- Firewall-Regeln auf dem Pi verwerfen auf diesem Anschluss alles andere, auch SSH, Pi-hole, andere Container und Weiterleitung ins Heimnetz.
- Je nach Anschluss muss in der FRITZ!Box die Kommunikation der Gastgeräte untereinander erlaubt sein. Damit erreichen sich auch die Gastgeräte gegenseitig. Vor der Einrichtung am Gerät prüfen.

Alternative: ein VLAN-fähiger Router hinter der FRITZ!Box.

Mit der lokalen CA sehen Gäste beim ersten Aufruf eine Zertifikatswarnung. HSTS bleibt deshalb aus,
sonst ließe sich die Warnung nicht bestätigen. Ein späterer Wechsel auf eine eigene Domain betrifft nur Caddy.
