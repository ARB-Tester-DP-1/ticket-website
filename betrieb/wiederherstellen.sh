#!/bin/sh
# Spielt eine Sicherung ein. Aufruf: betrieb/wiederherstellen.sh sicherungen/tickets-....tar.gz
set -eu
[ -r "${1:-}" ] || { echo "Aufruf: $0 DATEI" >&2; exit 1; }
datei="$(realpath "$1")"
cd "$(dirname "$0")/.."
docker compose stop app
trap 'docker compose up -d' EXIT
docker compose run --rm -T --no-deps app flask wiederherstellen < "$datei"
