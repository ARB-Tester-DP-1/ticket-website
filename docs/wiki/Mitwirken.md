# Mitwirken

## Repository-Struktur

```
ticket-website/
├── README.md                  # Kurzüberblick
├── LICENSE                    # MIT
├── compose.yaml               # startet alles auf dem Pi
├── compose.internet.yaml      # Zusatz für den Zugang aus dem Internet
├── compose.gaeste.yaml        # Zusatz für das Gästenetz
├── .env.example               # Vorlage für die Einstellungen
├── .github/workflows/
│   ├── build.yml              # Tests, Container, Freigabe für den Pi
│   ├── wiki.yml               # docs/wiki → GitHub-Wiki
│   └── pages.yml              # docs → Projektwebseite (MkDocs)
├── docs/
│   ├── wiki/                  # Quelle dieses Wikis
│   ├── ANLEITUNG_NUTZER.md    # Kurzanleitung zum Weitergeben
│   ├── ANLEITUNG.md           # Installation auf dem Pi
│   ├── ANLEITUNG_AUTOUPDATE.md
│   ├── ANLEITUNG_INTERNET.md
│   ├── ANLEITUNG_GAESTENETZ.md
│   ├── LOKAL_TESTEN.md        # Website auf dem PC
│   └── bilder/
├── server/
│   ├── web/                   # Website (Flask) + Tests, Dockerfile
│   ├── caddy/                 # HTTPS
│   └── gaestenetz/            # Firewall
└── betrieb/                   # sichern, wiederherstellen, aktualisieren
```

## Branches

| Branch | Zweck |
|---|---|
| `dev` | Entwicklung, wird bei jedem Push getestet |
| `main` | geprüfte Fassung, Änderungen nur per Pull Request |
| `pi` | setzt GitHub Actions, nie von Hand ändern |

```bash
git switch dev
# ändern, testen, committen
git push
# auf GitHub Pull Request von dev nach main öffnen, Prüfungen abwarten, mergen
```

## Regeln

| Thema | Regel |
|---|---|
| Geheimnisse | nie committen: `.env`, Schlüssel, Sicherungen. Vorlagen heißen `*.example` |
| Sprache | Doku, Kommentare und Bezeichner auf Deutsch, technische Begriffe dürfen englisch bleiben |
| Python | Versionen in `requirements.txt` festlegen; neue Funktionen mit Test |
| Rechte | neue Seiten mit Test in `test_rechte.py` |
| Skripte in `betrieb/` | mit Test in `betrieb/tests/`. `sicherung.sh` muss auch mit dem vorherigen Stand der Anwendung laufen, weil es beim Aktualisieren schon aus dem neuen kommt |
| Datenbank | Schemaänderungen müssen mit vorhandenen Daten und mit dem vorherigen Stand laufen, weil der Pi bei Fehlern zurückkehrt |
| Oberfläche | keine Farbverläufe, Schatten, Animationen oder Emojis; jede Änderung in allen vier Designs ansehen |
| Doku | Wiki-Seiten in `docs/wiki/` bearbeiten, neue Seiten in `Home.md`, `_Sidebar.md` und `mkdocs.yml` eintragen |

## Projektwebseite lokal ansehen

```bash
pip install -r .github/requirements-pages.txt
python .github/scripts/pages_prep.py
mkdocs serve          # → http://127.0.0.1:8000
```
