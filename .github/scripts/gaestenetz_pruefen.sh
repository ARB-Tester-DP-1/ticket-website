#!/bin/bash
# Prüft die Dienste für das Gästenetz mit echtem systemd, NetworkManager und nftables in einem
# Container. Statt des WLANs gibt es einen Ersatzanschluss (eine leere Bridge).
# Wichtigster Fall: Ist die Firewall-Datei fehlerhaft, darf das Gästenetz nach einem Neustart
# nicht verbunden sein.
set -euo pipefail
cd "$(dirname "$0")/../.."
name=ittickets-gaestetest
fehler=0

docker build -q -t "$name" - > /dev/null <<'DOCKER'
FROM ubuntu:24.04
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends \
    systemd systemd-sysv dbus network-manager nftables > /dev/null
# Sonst verwaltet NetworkManager unter Ubuntu nur WLAN
RUN touch /etc/NetworkManager/conf.d/10-globally-managed-devices.conf
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
DOCKER
trap 'docker rm -f "$name" > /dev/null 2>&1' EXIT
docker run -d --name "$name" --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
    --tmpfs /run --tmpfs /tmp "$name" > /dev/null

im() { docker exec "$name" "$@"; }
hochgefahren() {
    for _ in $(seq 60); do
        case "$(im systemctl is-system-running 2>/dev/null)" in running|degraded) return 0 ;; esac
        sleep 0.5
    done
    echo "Der Container ist nicht hochgefahren" >&2
    return 1
}
neustart() { docker restart -t 10 "$name" > /dev/null; hochgefahren; }
verbunden() { im nmcli -g GENERAL.STATE connection show gaeste | grep -q '^activated'; }
erwarten() {  # $1: ja/nein, $2: Beschreibung
    local ist=nein
    # "ja" darf kurz dauern, "nein" muss auch nach einer Weile noch gelten
    for _ in 1 2 3 4 5 6; do
        if verbunden; then ist=ja; else ist=nein; fi
        [ "$ist" = ja ] && break
        sleep 1
    done
    if [ "$ist" = "$1" ]; then echo "ok     $2: verbunden = $ist"
    else echo "FEHLER $2: verbunden = $ist"; fehler=1; fi
}

hochgefahren
docker cp -q server/gaestenetz/gaestenetz.nft "$name":/etc/ittickets-gaestenetz.nft
im sed -i 's/"wlan0"/"gast0"/' /etc/ittickets-gaestenetz.nft
for dienst in server/gaestenetz/*.service; do docker cp -q "$dienst" "$name":/etc/systemd/system/; done
im systemctl daemon-reload
im nmcli connection add type bridge bridge.stp no ifname gast0 con-name gaeste ${AUTOCONNECT:-autoconnect no} \
    ipv4.method manual ipv4.addresses 192.168.179.10/24 ipv4.never-default yes ipv6.method disabled > /dev/null
for dienst in server/gaestenetz/*.service; do im systemctl enable -q --now "$(basename "$dienst")"; done

erwarten ja "eingerichtet"
im nft list table inet ittickets_gaeste | grep -q 'iifname != "gast0" accept'
neustart
erwarten ja "Neustart mit gültiger Firewall"
im systemctl restart NetworkManager
erwarten ja "NetworkManager neu gestartet"

im cp /etc/ittickets-gaestenetz.nft /root/gut.nft
im sed -i 's/^table inet/tabelle inet/' /etc/ittickets-gaestenetz.nft
neustart
if im systemctl is-active -q ittickets-gaestenetz; then echo "FEHLER Die Firewall hätte scheitern müssen"; fehler=1; fi
erwarten nein "Neustart mit fehlerhafter Firewall"

im cp /root/gut.nft /etc/ittickets-gaestenetz.nft
im systemctl start ittickets-gaeste-verbindung
erwarten ja "Firewall-Datei berichtigt"
exit "$fehler"
