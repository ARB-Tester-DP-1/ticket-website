# Architektur

```mermaid
flowchart LR
    I[Geräte im Internet] -- "HTTPS 443" --> R[FRITZ!Box<br/>Portfreigabe] -- "8443" --> C
    H[Geräte im Heimnetz] -- "HTTPS 8443" --> C
    G[Geräte im Gästenetz] -- "HTTPS 8443" --> F[Firewall<br/>nftables] --> C
    subgraph Docker auf dem Pi
        C[caddy] -- "internes Netz" --> A[app<br/>Flask, gunicorn]
        A --> D[(Volume daten<br/>SQLite, Bilder)]
        C --> Z[(Volume caddy<br/>Zertifikate, lokale CA)]
    end
```

Nur `caddy` veröffentlicht einen Port. `app` hat keinen Zugang zum Internet oder Heimnetz, erreicht aber [Dienste auf dem Pi selbst](Sicherheit.md#zu-beachten). Ohne Vorwissen erklärt: [So funktioniert es](So-funktioniert-es.md).

## Zugänge

| Zugang | Adresse | Zertifikat | Einschalten |
|---|---|---|---|
| Heimnetz | `https://<IP des Pi>:8443` | lokale CA | immer an |
| Internet | `https://<Name>` | Let's Encrypt | `compose.internet.yaml`, Portfreigabe 443 auf 8443 |
| Gästenetz | `https://<IP im Gästenetz>:8443` | lokale CA | `compose.gaeste.yaml`, Firewall |

Let's Encrypt prüft über Port 443 (TLS-ALPN-01), dass der Name zu diesem Anschluss gehört. Port 80 bleibt deshalb geschlossen. Den Namen hält DynDNS aktuell, zum Beispiel DuckDNS.

## Entscheidungen

| Teil | Wahl | Grund |
|---|---|---|
| Anwendung | Python, Flask, Jinja | wenig Code, HTML kommt fertig vom Server, kein Build-Schritt, automatisches Maskieren gegen XSS |
| Datenbank | SQLite | eine Datei, kein eigener Dienst, einfache Sicherung |
| Passwörter | Argon2id | aktueller Standard |
| Bilder | Pillow | prüft den Inhalt, speichert das Bild neu und entfernt dabei Standortdaten |
| HTTPS | Caddy | Zertifikate werden automatisch erneuert; im Heimnetz mit lokaler CA ohne externen Dienst |
| Zweiter Faktor | TOTP | funktioniert mit jeder Authenticator-App, ohne SMS und ohne externen Dienst |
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
    A[Neuer Stand auf pi] --> B[Bauen] -- klappt --> S[Daten sichern] --> C[Starten]
    B -- "scheitert, z. B. kein Netz" --> W[beim nächsten Lauf erneut versuchen]
    C --> E{Antwortet die Website?}
    E -- ja --> F[fertig]
    E -- nein --> G[bisherigen Stand wieder starten] --> H[diesen Stand nicht erneut versuchen]
```
