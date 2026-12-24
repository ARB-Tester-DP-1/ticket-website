#!/bin/bash
# Holt den von GitHub geprueften Stand (Branch "pi") und startet ihn.
# Erneuert ausserdem einmal pro Woche die Basis-Images, damit Sicherheitsupdates ankommen.
# Sichert vorher die Daten und kehrt bei einem Fehler zum bisherigen Stand zurueck.
# Wird vom Timer ittickets-update aufgerufen, geht auch von Hand.
set -euo pipefail

erreichbar() {
    local adresse
    adresse="$(docker compose port caddy 8443 | head -n 1)" || return 1
    curl -fsSk --noproxy '*' --max-time 10 --retry 5 --retry-delay 2 --retry-all-errors \
        -o /dev/null "https://$adresse/gesund"
}

CADDY=caddy:2.11-alpine   # wie in compose.yaml

# Merkdateien in .git. Nur ein Eintrag in "laeuft" zaehlt als erledigt: HEAD wechselt schon
# vor dem Bauen und sagt nach einem Abbruch nicht, was wirklich laeuft.
LAEUFT=.git/ittickets-laeuft                  # zuletzt erfolgreich gestarteter Commit
UNTERBROCHEN=.git/ittickets-unterbrochen      # nur waehrend einer Aktualisierung: Commit fuer die Rueckkehr,
                                              # zweite Zeile "gesichert", sobald die Daten gesichert sind
FEHLSCHLAG=.git/ittickets-fehlgeschlagen      # Commit, der nicht startet und nicht erneut versucht wird

merken() {  # $1: Datei, weitere Angaben: Zeilen. Auch bei Stromausfall ganz oder gar nicht
    local datei="$1"; shift
    printf '%s\n' "$@" > "$datei.teil"
    sync "$datei.teil"
    mv "$datei.teil" "$datei"
}

gemerkt() {  # liefert den Commit aus der Datei $1, wenn es ihn gibt
    git rev-parse --verify --quiet "$(head -n 1 "$1" 2>/dev/null)^{commit}"
}

basis_faellig() {
    [ -z "$(find .git/ittickets-basis -mtime -7 2>/dev/null)" ]
}

starten() {  # $1: Caddyfile geaendert (ja/nein), weitere Angaben gehen an docker compose up
    local caddy="$1"; shift
    docker compose up -d --wait --wait-timeout 180 "$@" || return 1
    if [ "$caddy" = ja ]; then
        docker compose up -d --wait --wait-timeout 60 --no-deps --force-recreate caddy || return 1
    fi
    erreichbar
}

bauen() {  # $1: stand oder basis
    if [ "$1" = basis ]; then
        docker compose pull --quiet caddy && docker compose build --pull
    else
        # Nennt compose.yaml eine neue Caddy-Version, sie schon hier holen: Fehlt erst beim
        # Starten das Netz, gaelte der Stand als defekt
        local caddy
        if caddy="$(docker compose config --images 2>/dev/null | grep '^caddy:')"; then
            docker image inspect "$caddy" > /dev/null 2>&1 || docker compose pull --quiet caddy || return 1
        fi
        docker compose build
    fi
}

zurueck() {  # $1: bisheriger Commit, $2: Caddyfile geaendert (ja/nein)
    git checkout --quiet --detach "$1"
    docker tag ittickets-app:vorher ittickets-app:latest 2>/dev/null || true
    docker tag ittickets-caddy:vorher "$CADDY" 2>/dev/null || true
    if starten "$2" --no-build; then
        merken "$LAEUFT" "$1"
        rm -f "$UNTERBROCHEN"
        echo "Der bisherige Stand läuft wieder." >&2
    else
        # UNTERBROCHEN bleibt liegen, der naechste Lauf versucht die Rueckkehr erneut
        echo "Auch der bisherige Stand startet nicht. Bitte nachsehen." >&2
    fi
}

haupt() {
    cd "$(dirname "$(readlink -f "$0")")/.."
    exec 9> .git/ittickets-update.lock
    flock -n 9 || { echo "Eine Aktualisierung oder Wiederherstellung läuft bereits."; exit 0; }

    git fetch --quiet origin +refs/heads/pi:refs/remotes/origin/pi
    local alt neu caddy=nein art=stand fortsetzung=nein gesichert=nein
    alt="$(gemerkt "$LAEUFT" || gemerkt "$UNTERBROCHEN" || git rev-parse HEAD)"
    neu="$(git rev-parse refs/remotes/origin/pi)"
    # Ein aelterer Eintrag stammt von einem Lauf, der ganz am Ende abbrach. Dann ist nichts offen.
    if [ "$(gemerkt "$UNTERBROCHEN")" = "$alt" ]; then
        fortsetzung=ja caddy=ja  # mit welcher Datei Caddy gerade laeuft, ist nicht bekannt
        [ "$(sed -n 2p "$UNTERBROCHEN")" != gesichert ] || gesichert=ja
        echo "Die letzte Aktualisierung wurde unterbrochen."
    fi
    # Fehlt LAEUFT (erster Lauf), wird der aktuelle Stand einmal gebaut und gestartet
    if [ "$fortsetzung" = nein ] && [ -e "$LAEUFT" ] && [ "$alt" = "$neu" ] && [ "$(git rev-parse HEAD)" = "$neu" ]; then
        basis_faellig || exit 0
        art=basis
    elif [ "$(cat "$FEHLSCHLAG" 2>/dev/null)" = "$neu" ] && [ "${1:-}" != "--erneut" ]; then
        echo "Stand ${neu:0:7} ist bereits gescheitert. Neuer Versuch mit: $0 --erneut"
        if [ "$fortsetzung" = ja ]; then
            art=rueckkehr
        else
            basis_faellig || exit 0
            art=basis neu="$alt"
        fi
    fi
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        echo "Dateien im Projektordner wurden von Hand geändert, es wird nichts aktualisiert:" >&2
        git status --short --untracked-files=no >&2
        exit 1
    fi
    git diff --quiet "$alt" "$neu" -- server/caddy || caddy=ja
    if [ "$art" = rueckkehr ]; then
        zurueck "$alt" "$caddy"
        exit 1
    elif [ "$art" = basis ]; then
        echo "Wöchentliche Erneuerung der Basis-Images"
        # Klappt es heute nicht, folgt morgen der naechste Versuch
        touch -d "-6 days" .git/ittickets-basis
    else
        echo "Aktualisiere ${alt:0:7} -> ${neu:0:7}"
    fi

    local laufend vorvorher=""
    laufend="$(docker compose ps --quiet --status running app)"
    # Nach einem Abbruch kann "latest" schon der neue Stand sein, "vorher" stimmt dann noch
    if [ "$fortsetzung" = nein ]; then
        vorvorher="$(docker image inspect --format '{{.Id}}' ittickets-app:vorher 2>/dev/null || true)"
        docker tag ittickets-app:latest ittickets-app:vorher 2>/dev/null || true
        docker tag "$CADDY" ittickets-caddy:vorher 2>/dev/null || true
        merken "$UNTERBROCHEN" "$alt"
    fi

    git checkout --quiet --detach "$neu"
    # Bauen veraendert nichts am laufenden Stand. Daher erst danach sichern: Bei einem
    # Netzausfall verdraengen sonst die Versuche alle 10 Minuten die aelteren Sicherungen.
    if ! bauen "$art"; then
        echo "Bauen gescheitert, vermutlich fehlt das Netz. Neuer Versuch beim nächsten Lauf." >&2
        if [ "$fortsetzung" = nein ]; then caddy=nein; fi  # Caddy laeuft noch mit der alten Datei
        zurueck "$alt" "$caddy"
        exit 1
    fi

    # Eine laufende Anwendung wird immer zuerst gesichert, sonst Abbruch. sicherung.sh ist hier
    # schon das des neuen Stands und muss mit der bisherigen Anwendung zurechtkommen.
    # Ausnahme: Vor dem Abbruch wurde gesichert, und jetzt laeuft womoeglich ein defekter Stand.
    if [ -n "$laufend" ]; then
        if betrieb/sicherung.sh sicherungen/vor-update; then
            merken "$UNTERBROCHEN" "$alt" gesichert
        elif [ "$gesichert" = nein ]; then
            echo "Die Sicherung ist gescheitert, es wird nicht aktualisiert." >&2
            if [ "$fortsetzung" = nein ]; then caddy=nein; fi
            zurueck "$alt" "$caddy"
            exit 1
        fi
    fi

    if starten "$caddy" --no-build; then
        merken "$LAEUFT" "$neu"
        rm -f "$UNTERBROCHEN"
        if [ "$art" = basis ]; then touch .git/ittickets-basis; else rm -f "$FEHLSCHLAG"; fi
        # Nur das eigene, nicht mehr benoetigte Abbild entfernen
        if [ -n "$vorvorher" ] && [ "$vorvorher" != "$(docker image inspect --format '{{.Id}}' ittickets-app:latest)" ]; then docker image rm "$vorvorher" > /dev/null 2>&1 || true; fi
        echo "Fertig: $(git log -1 --format='%h %s')"
        exit 0
    fi

    echo "Der neue Stand läuft nicht. Zurück zu ${alt:0:7}." >&2
    docker compose logs --tail 30 >&2 || true
    if [ "$art" = stand ] && [ "$alt" != "$neu" ]; then merken "$FEHLSCHLAG" "$neu"; fi
    zurueck "$alt" "$caddy"
    exit 1
}

# Als Funktion: Das Skript darf sich beim Aktualisieren selbst ersetzen
haupt "$@"
exit
