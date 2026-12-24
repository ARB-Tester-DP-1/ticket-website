# IT-Tickets

[![Build](https://github.com/ARB-Tester-DP-1/ticket-website/actions/workflows/build.yml/badge.svg)](https://github.com/ARB-Tester-DP-1/ticket-website/actions/workflows/build.yml)
[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-blue.svg)](LICENSE)

Ein Ticketsystem für das Heimnetz. Familie und Gäste melden Probleme mit WLAN, Drucker oder PC, der Admin bearbeitet sie. Läuft mit Docker Compose auf einem Raspberry Pi, ohne externe Dienste im Betrieb.

![Ticketliste im Design Windows XP](docs/bilder/design-xp.png)

> **Hinweis:** Zunächst nur im Heimnetz erreichbar. Eine Portfreigabe ins Internet nur nach [Anleitung](docs/ANLEITUNG_INTERNET.md) einrichten.

```mermaid
flowchart LR
    B[Browser] -- "HTTPS" --> C[Caddy]
    subgraph Pi[Raspberry Pi]
        C --> A[Website<br/>Flask] --> D[(SQLite<br/>und Bilder)]
    end
    G[GitHub Actions<br/>Tests] -- "Branch pi" --> R[Repository]
    Pi -. "fragt alle 10 min nach" .-> R
```

## Dokumentation

| | |
|---|---|
| 💡 **[So funktioniert es](docs/wiki/So-funktioniert-es.md)** | Das ganze Projekt einfach erklärt |
| 🎫 **[Kurzanleitung für Nutzer](docs/ANLEITUNG_NUTZER.md)** | Anmelden und Tickets schreiben, zum Weitergeben |
| 📖 **[Wiki](docs/wiki/Home.md)** | vollständige Dokumentation: Architektur, Bedienung, Website, Datenbank, Sicherheit, Sicherung, Fehlersuche, FAQ |
| 🧪 **[Lokal testen](docs/LOKAL_TESTEN.md)** | Website mit Testdaten auf dem eigenen PC, ohne Raspberry Pi und Docker |
| 🔧 **[Installation](docs/ANLEITUNG.md)** | Einrichtung auf dem Raspberry Pi, Zertifikat, Testdaten |
| 🔄 **[Automatische Aktualisierung](docs/ANLEITUNG_AUTOUPDATE.md)** | Der Pi holt sich geprüfte Stände selbst |
| 🌐 **[Zugang aus dem Internet](docs/ANLEITUNG_INTERNET.md)** | Eigene Adresse mit gültigem Zertifikat, ohne VPN |
| 📶 **[Gästenetz](docs/ANLEITUNG_GAESTENETZ.md)** | Zugang für Gäste mit einer FRITZ!Box |

Das Wiki liegt als Quelle in [`docs/wiki/`](docs/wiki).

## Stand

| Bereich | Stand |
|---|---|
| Website (Anmeldung, Tickets, Bilder, Verwaltung, vier Designs) | ✅ getestet |
| Sicherung und Wiederherstellung | ✅ getestet |
| CI: Tests, Container auf ARM64, Projektseite, Linkprüfung | ✅ |
| Automatische Aktualisierung | ✅ läuft auf dem Pi |
| Zwei-Faktor-Anmeldung | ✅ getestet |
| Zugang aus dem Internet | ✅ läuft mit FRITZ!Box und DuckDNS |
| Zugang aus dem Gästenetz | ✅ simuliert · ⏳ mit echter FRITZ!Box ungetestet |

Details und nächste Schritte: [Roadmap](docs/wiki/Roadmap.md).

## Schnellstart

**Auf dem PC ausprobieren** (Linux/macOS; Windows-Befehle in [LOKAL_TESTEN.md](docs/LOKAL_TESTEN.md)):

```bash
git clone https://github.com/ARB-Tester-DP-1/ticket-website.git && cd ticket-website/server/web
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=tickets TICKETS_SICHERE_COOKIES=0
flask testdaten        # zeigt die Startpasswörter
flask run              # → http://127.0.0.1:5000
```

**Auf dem Raspberry Pi:**

```bash
cp .env.example .env   # IP-Adresse des Pi eintragen
docker compose up -d --build
docker compose exec app flask admin-anlegen meinname "Mein Name"
```

## Aufbau

| Teil | Technik | Ordner |
|---|---|---|
| Website | Python, Flask, SQLite | [`server/web/`](server/web) |
| HTTPS | Caddy mit eigener lokaler Zertifizierungsstelle | [`server/caddy/`](server/caddy) |
| Firewall Gästenetz | nftables, systemd | [`server/gaestenetz/`](server/gaestenetz) |
| Betrieb | Skripte für Sicherung und Aktualisierung | [`betrieb/`](betrieb) |
| Doku | Markdown, Mermaid | [`docs/`](docs) |

## Lizenz

MIT, siehe [`LICENSE`](LICENSE).
