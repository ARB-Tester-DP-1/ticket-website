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
| Python | neue Funktionen mit Test; Pakete nur wie [unten](#python-pakete-ändern) ändern |
| Rechte | neue Seiten mit Test in `test_rechte.py` |
| Skripte in `betrieb/` | mit Test in `betrieb/tests/`. `sicherung.sh` muss auch mit dem vorherigen Stand der Anwendung laufen, weil es beim Aktualisieren schon aus dem neuen kommt |
| Datenbank | Schemaänderungen müssen mit vorhandenen Daten und mit dem vorherigen Stand laufen, weil der Pi bei Fehlern zurückkehrt |
| Oberfläche | keine Farbverläufe, Schatten, Animationen oder Emojis; jede Änderung in allen vier Designs ansehen |
| Doku | Wiki-Seiten in `docs/wiki/` bearbeiten, neue Seiten in `Home.md`, `_Sidebar.md` und `mkdocs.yml` eintragen |

## Python-Pakete ändern

Direkt benötigte Pakete stehen in `requirements.in`, für Tests in `requirements-dev.in`. Daraus erzeugt `pip-compile` die `.txt`-Dateien mit allen Abhängigkeiten, Versionen und Prüfsummen. Die `.txt`-Dateien nie von Hand ändern. Mit Python 3.13, wie im Dockerfile:

```bash
cd server/web
pip install pip-tools
pip-compile --generate-hashes --strip-extras --output-file=requirements.txt requirements.in
pip-compile --generate-hashes --strip-extras --output-file=requirements-dev.txt requirements-dev.in
```

Neue Versionen, auch der indirekten Pakete, meldet Dependabot als Pull Request nach `dev`.

## Projektwebseite lokal ansehen

```bash
pip install -r .github/requirements-pages.txt
python .github/scripts/pages_prep.py
mkdocs serve          # → http://127.0.0.1:8000
```
