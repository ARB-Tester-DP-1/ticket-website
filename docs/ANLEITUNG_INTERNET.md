# Zugang aus dem Internet

Danach öffnen Leute ohne VPN einfach einen Link wie `https://meinname.duckdns.org`, mit gültigem Zertifikat und ohne Warnung.

**Reihenfolge einhalten: Die Portfreigabe kommt zuletzt.** Ab dann kann jeder im Internet die Anmeldeseite sehen.

## 1. Voraussetzungen

- Das Ticketsystem läuft auf dem Pi, und die Zwei-Faktor-Anmeldung ist für **jeden** Admin eingerichtet.
- Die FRITZ!Box hat eine eigene öffentliche IPv4-Adresse. Unter Internet > Online-Monitor darf nicht "DS-Lite" stehen, und die Adresse darf nicht mit `100.64` bis `100.127` beginnen.
- Die [tägliche Sicherung](wiki/Sicherung.md) ist eingerichtet.
- Testkonten und nicht mehr benutzte Konten sind deaktiviert.

## 2. Adresse anlegen

Die IP-Adresse zu Hause kann sich ändern. Ein DynDNS-Name zeigt immer auf die aktuelle. Beispiel mit dem kostenlosen Dienst [DuckDNS](https://www.duckdns.org):

1. Dort anmelden, einen Namen anlegen und das **Token** kopieren. Es ist geheim.
2. In der FRITZ!Box unter Internet > Freigaben > DynDNS eintragen:

   | Feld | Wert |
   |---|---|
   | Anbieter | Benutzerdefiniert |
   | Update-URL | `https://www.duckdns.org/update?domains=meinname&token=TOKEN&ip=<ipaddr>` |
   | Domainname | `meinname.duckdns.org` |
   | Benutzername, Kennwort | beliebig, wird nicht benutzt |

   `meinname` und `TOKEN` ersetzen, `<ipaddr>` genau so stehen lassen.
3. Prüfen: `nslookup meinname.duckdns.org 1.1.1.1` zeigt die Adresse aus dem Online-Monitor.

DuckDNS kennt nur Name und IP-Adresse, die Tickets laufen nicht darüber.

**Warum nicht die MyFRITZ!-Adresse?** Sie hat meist auch eine IPv6-Adresse. Die führt im Heimnetz zur FRITZ!Box oder zu Pi-hole statt zum Ticketsystem.

**Eigene Domain:** beim Anbieter einen CNAME-Eintrag, z. B. `tickets.meinedomain.de`, auf `meinname.duckdns.org` setzen und in Schritt 3 die eigene Adresse verwenden.

## 3. Ticketsystem einstellen

In `.env` auf dem Pi ergänzen:

```
TICKET_DOMAIN=meinname.duckdns.org
COMPOSE_FILE=compose.yaml:compose.internet.yaml
```

```sh
docker compose up -d
```

Im Heimnetz funktioniert `https://<IP-Adresse>:8443` weiter wie bisher.

## 4. Portfreigabe

FRITZ!Box: Internet > Freigaben > Portfreigaben > Gerät für Freigaben hinzufügen.

1. Den Pi auswählen. "Selbstständige Portfreigaben erlauben" bleibt **aus**.
2. Neue Freigabe > Portfreigabe > Anwendung "Andere Anwendung":

   | Feld | Wert |
   |---|---|
   | Protokoll | TCP |
   | Port an Gerät | 8443 bis 8443 |
   | Port extern gewünscht | 443 |
   | Internetzugriff | nur IPv4 |

3. Speichern und prüfen, dass wirklich 443 vergeben wurde. Je nach FRITZ!OS heißen die Felder etwas anders.

**Keine weiteren Ports freigeben**, vor allem nicht 22 (SSH), 53 und 80 (Pi-hole). "Exposed Host" nie einschalten.

## 5. Prüfen

Das Zertifikat kommt meist innerhalb weniger Minuten:

```sh
docker compose restart caddy
docker compose logs caddy --since 5m | grep -i -E 'certificate obtained|error'
```

Mit dem Handy **ohne WLAN**:

- `https://meinname.duckdns.org` zeigt die Anmeldung ohne Warnung.
- `http://meinname.duckdns.org` und `https://meinname.duckdns.org:8443` laden nicht.

## Konten für andere

- Für jede Person ein eigenes Konto anlegen und das Startpasswort persönlich weitergeben.
- Zwei-Faktor-Anmeldung empfehlen: Mein Konto > Zwei-Faktor-Anmeldung.
- Nicht mehr benötigte Konten deaktivieren.

## Wieder abschalten

Portfreigabe in der FRITZ!Box löschen, das wirkt sofort. Danach die beiden Zeilen aus `.env` entfernen und `docker compose up -d` ausführen.

## Wenn es nicht klappt

| Problem | Lösung |
|---|---|
| Zertifikat wird nicht ausgestellt | Freigabe 443 auf 8443 prüfen, `nslookup` aus Schritt 2 wiederholen. Danach `docker compose restart caddy` |
| "too many failed authorizations" im Protokoll | Let's Encrypt begrenzt Versuche. Ursache beheben und eine Stunde warten |
| Port 443 ist schon vergeben | Ist der Fernzugriff auf die FRITZ!Box eingeschaltet, dort einen anderen Port wählen (Internet > Freigaben > FRITZ!Box-Dienste) oder ihn ausschalten |
| Geht von außen, aber nicht zu Hause | Manche Pi-hole-Listen sperren `duckdns.org`. Die eigene Adresse in Pi-hole erlauben oder zu Hause die IP-Adresse benutzen |
