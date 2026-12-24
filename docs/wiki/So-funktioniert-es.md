# So funktioniert es – einfach erklärt

Ohne Vorwissen: was passiert, wenn jemand ein Ticket schreibt, und wie Änderungen auf den Pi kommen.

## Ein Ticket kommt an

```mermaid
flowchart LR
    B[Handy oder PC<br/>irgendwo] -- "1. Wo ist die Seite?" --> D[DuckDNS<br/>Telefonbuch]
    B -- "2. verschlüsselt" --> F[FRITZ!Box<br/>Haustür]
    F -- "3. nur eine Tür ist offen" --> C[Caddy<br/>Empfang]
    subgraph Pi[Raspberry Pi zu Hause]
        C -- "4." --> A[Ticketsystem<br/>Sachbearbeiter]
        A -- "5." --> S[(Datenbank<br/>Aktenschrank)]
    end
```

| Teil | Vergleich | Aufgabe |
|---|---|---|
| DuckDNS | Telefonbuch | kennt zum Namen der Seite die aktuelle Adresse des Internetanschlusses. Die Tickets sieht der Dienst nicht |
| FRITZ!Box | Haustür | lässt von außen nur Anfragen an das Ticketsystem durch |
| Caddy | Empfang | sorgt für die verschlüsselte Verbindung (das Schloss im Browser) und reicht Anfragen weiter |
| Ticketsystem | Sachbearbeiter | prüft, wer du bist und was du darfst, und baut die Seiten |
| Datenbank | Aktenschrank | bewahrt Konten und Tickets auf. Bilder liegen daneben als Dateien |

Zu Hause geht es auch direkt über die IP-Adresse des Pi, dann ohne Internet und DuckDNS.

Caddy und Ticketsystem laufen in **Docker**, also in abgeschlossenen Behältern. Andere Programme auf dem Pi, zum Beispiel Pi-hole, bleiben davon unberührt.

## Eine Änderung kommt auf den Pi

```mermaid
flowchart LR
    E[Änderung<br/>auf dev] --> P[Pull Request<br/>Vorschlag] --> M[main<br/>angenommen] --> T{Tests<br/>bestanden?}
    T -- ja --> F[pi<br/>freigegeben]
    T -- nein --> X[Pi bleibt,<br/>wie er ist]
    R[Raspberry Pi] -. "fragt alle 10 min:<br/>Gibt es etwas Neues?" .-> F
```

Der Pi sichert vor jeder Aktualisierung die Daten. Startet die neue Version nicht, nimmt er wieder die alte.

GitHub kennt nur den Programmcode. **Tickets, Konten und Passwörter bleiben auf dem Pi.**

## Was das System schützt

- Jeder sieht nur seine eigenen Tickets, Admins sehen alle.
- Admins brauchen zusätzlich zum Passwort einen Code vom Handy.
- Nach mehreren falschen Passwörtern wird die Anmeldung gesperrt.
- Passwörter werden nur als Hash gespeichert, also nicht lesbar.

## Weiterlesen

Technisch genauer: [Architektur](Architektur.md) und [Sicherheit](Sicherheit.md).
