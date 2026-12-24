#!/bin/sh
# Sichert Datenbank und Bilder im laufenden Betrieb. Aufruf: betrieb/sicherung.sh [Zielordner]
# Behaelt die letzten 30 Sicherungen.
set -eu
umask 077
cd "$(dirname "$0")/.."
ziel="${1:-sicherungen}"
mkdir -p "$ziel"
datei="$ziel/tickets-$(date +%Y%m%d-%H%M%S).tar.gz"
trap 'rm -f "$datei.teil"' EXIT
docker compose exec -T app flask sicherung > "$datei.teil"
gzip -t "$datei.teil"
mv "$datei.teil" "$datei"
ls -1t "$ziel"/tickets-*.tar.gz | tail -n +31 | while IFS= read -r alt; do rm -f -- "$alt"; done
echo "Gesichert: $datei"
