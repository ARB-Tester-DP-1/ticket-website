#!/bin/sh
# Spielt eine Sicherung ein. Aufruf: betrieb/wiederherstellen.sh sicherungen/tickets-....tar.gz
set -eu
[ -r "${1:-}" ] || { echo "Aufruf: $0 DATEI" >&2; exit 1; }
datei="$(realpath "$1")"
cd "$(dirname "$0")/.."
# Dieselbe Sperre wie aktualisieren.sh, sonst startet der Timer die Anwendung mittendrin
if [ -d .git ]; then
    exec 9> .git/ittickets-update.lock
    flock -n 9 || { echo "Warte, bis die laufende Aktualisierung fertig ist ..."; flock 9; }
fi
docker compose stop app
trap 'docker compose up -d' EXIT
docker compose run --rm -T --no-deps app flask wiederherstellen < "$datei"
