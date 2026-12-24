# Architektur

```mermaid
flowchart LR
    H[Geräte im Heimnetz] -- "HTTPS 8443" --> C
    G[Geräte im Gästenetz] -- "HTTPS 8443" --> F[Firewall<br/>nftables] --> C
    subgraph Docker auf dem Pi
        C[caddy] -- "internes Netz" --> A[app<br/>Flask, gunicorn]
        A --> D[(Volume daten<br/>SQLite, Bilder)]
        C --> Z[(Volume caddy<br/>lokale CA)]
    end
```

Nur `caddy` veröffentlicht einen Port. `app` hat keinen Zugang zum Internet oder Heimnetz.

## Entscheidungen

| Teil | Wahl | Grund |
|---|---|---|
| Anwendung | Python, Flask, Jinja | wenig Code, HTML kommt fertig vom Server, kein Build-Schritt, automatisches Maskieren gegen XSS |
| Datenbank | SQLite | eine Datei, kein eigener Dienst, einfache Sicherung |
| Passwörter | Argon2id | aktueller Standard |
| Bilder | Pillow | prüft den Inhalt, speichert das Bild neu und entfernt dabei Standortdaten |
| HTTPS | Caddy mit lokaler CA | Zertifikate werden automatisch erneuert, kein externer Dienst |
| Port | 8443 an einer festen IP | 53, 80 und 443 bleiben frei, Pi-hole bleibt unberührt |

## Vom Code zum Pi

```mermaid
flowchart LR
    D[dev] -- Pull Request --> M[main] -- "alle Prüfungen grün" --> P[pi]
    R[Raspberry Pi] -. "fragt alle 10 min nach" .-> P
```

Der Pi holt sich den Stand selbst. GitHub braucht deshalb keinen Zugang zum Heimnetz.

```mermaid
flowchart TD
    A[Neuer Stand auf pi] --> B[Daten sichern] --> C[Bauen und starten]
    C --> E{Antwortet die Website?}
    E -- ja --> F[fertig]
    E -- nein --> G[bisherigen Stand wieder starten] --> H[diesen Stand nicht erneut versuchen]
```
