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
        docker compose build
    fi
}

haupt() {
    cd "$(dirname "$(readlink -f "$0")")/.."
    exec 9> .git/ittickets-update.lock
    flock -n 9 || { echo "Eine Aktualisierung läuft bereits."; exit 0; }

    git fetch --quiet origin +refs/heads/pi:refs/remotes/origin/pi
    local alt neu fehlschlag=.git/ittickets-fehlgeschlagen caddy=nein art=stand
    alt="$(git rev-parse HEAD)"
    neu="$(git rev-parse refs/remotes/origin/pi)"
    if [ "$alt" = "$neu" ]; then
        basis_faellig || exit 0
        art=basis
    elif [ "$(cat "$fehlschlag" 2>/dev/null)" = "$neu" ] && [ "${1:-}" != "--erneut" ]; then
        echo "Stand ${neu:0:7} ist bereits gescheitert. Neuer Versuch mit: $0 --erneut"
        basis_faellig || exit 0
        art=basis neu="$alt"
    fi
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        echo "Dateien im Projektordner wurden von Hand geändert, es wird nichts aktualisiert:" >&2
        git status --short --untracked-files=no >&2
        exit 1
    fi
    if [ "$art" = basis ]; then
        echo "Wöchentliche Erneuerung der Basis-Images"
        # Klappt es heute nicht, folgt morgen der naechste Versuch
        touch -d "-6 days" .git/ittickets-basis
    else
        echo "Aktualisiere ${alt:0:7} -> ${neu:0:7}"
    fi

    # Eine laufende Anwendung wird immer zuerst gesichert, sonst Abbruch
    if [ -n "$(docker compose ps --quiet --status running app)" ]; then
        betrieb/sicherung.sh sicherungen/vor-update
    fi
    local vorvorher
    vorvorher="$(docker image inspect --format '{{.Id}}' ittickets-app:vorher 2>/dev/null || true)"
    docker tag ittickets-app:latest ittickets-app:vorher 2>/dev/null || true
    docker tag "$CADDY" ittickets-caddy:vorher 2>/dev/null || true
    git diff --quiet "$alt" "$neu" -- server/caddy || caddy=ja

    git checkout --quiet --detach "$neu"
    if bauen "$art" && starten "$caddy" --no-build; then
        if [ "$art" = basis ]; then touch .git/ittickets-basis; else rm -f "$fehlschlag"; fi
        # Nur das eigene, nicht mehr benoetigte Abbild entfernen
        if [ -n "$vorvorher" ] && [ "$vorvorher" != "$(docker image inspect --format '{{.Id}}' ittickets-app:latest)" ]; then docker image rm "$vorvorher" > /dev/null 2>&1 || true; fi
        echo "Fertig: $(git log -1 --format='%h %s')"
        exit 0
    fi

    echo "Der neue Stand läuft nicht. Zurück zu ${alt:0:7}." >&2
    docker compose logs --tail 30 >&2 || true
    if [ "$art" = stand ]; then echo "$neu" > "$fehlschlag"; fi
    git checkout --quiet --detach "$alt"
    docker tag ittickets-app:vorher ittickets-app:latest 2>/dev/null || true
    docker tag ittickets-caddy:vorher "$CADDY" 2>/dev/null || true
    if starten "$caddy" --no-build; then
        echo "Der bisherige Stand läuft wieder." >&2
    else
        echo "Auch der bisherige Stand startet nicht. Bitte nachsehen." >&2
    fi
    exit 1
}

# Als Funktion: Das Skript darf sich beim Aktualisieren selbst ersetzen
haupt "$@"
exit
