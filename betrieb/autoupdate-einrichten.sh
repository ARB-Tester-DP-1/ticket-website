#!/bin/bash
# Richtet auf dem Pi die automatische Aktualisierung ein (alle 10 Minuten).
# Als normaler Benutzer aufrufen, der Docker benutzen darf.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
ordner="$PWD"
if [ "$(id -u)" = 0 ]; then echo "Bitte ohne sudo aufrufen." >&2; exit 1; fi
[ -f .env ] || { echo "Zuerst .env anlegen, siehe docs/ANLEITUNG.md." >&2; exit 1; }
docker compose version > /dev/null
docker info > /dev/null 2>&1 || { echo "Kein Zugriff auf Docker. Benutzer in die Gruppe docker aufnehmen." >&2; exit 1; }
git ls-remote --exit-code origin refs/heads/pi > /dev/null ||
    { echo "Der Branch pi ist nicht erreichbar. Deploy-Key prüfen, siehe docs/ANLEITUNG_AUTOUPDATE.md." >&2; exit 1; }

sudo tee /etc/systemd/system/ittickets-update.service > /dev/null <<EOF
[Unit]
Description=IT-Tickets aktualisieren
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
User=$(id -un)
WorkingDirectory=$ordner
ExecStart=/bin/bash "$ordner/betrieb/aktualisieren.sh"
TimeoutStartSec=30min
EOF
sudo tee /etc/systemd/system/ittickets-update.timer > /dev/null <<'EOF'
[Unit]
Description=IT-Tickets regelmaessig aktualisieren

[Timer]
OnBootSec=5min
OnUnitInactiveSec=10min
RandomizedDelaySec=1min

[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now ittickets-update.timer
echo "Eingerichtet. Verlauf: journalctl -u ittickets-update"
