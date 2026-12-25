# Zugang aus dem Gästenetz (FRITZ!Box)

Die FRITZ!Box trennt Gäste- und Heimnetz vollständig und kennt keine Ausnahme für einzelne Geräte. Der Pi bekommt deshalb einen zweiten Anschluss im Gästenetz. Eine Firewall auf dem Pi lässt dort nur das Ticketsystem zu.

**Reihenfolge einhalten: erst die Firewall, dann das Gästenetz verbinden.**

Annahmen in den Beispielen: Heimnetz über LAN-Kabel (`eth0`), Gästenetz über WLAN (`wlan0`), Gästenetz `192.168.179.0/24`. Alternativ zum WLAN geht ein USB-LAN-Adapter an LAN 4 der FRITZ!Box (Heimnetz > Netzwerk > Netzwerkeinstellungen > Gastzugang für LAN 4). Der Anschluss heißt dann meist `eth1`.

## 1. Firewall

Datei kopieren und in der Kopie oben Anschluss und Gäste-Adresse des Pi eintragen:

```sh
sudo cp server/gaestenetz/gaestenetz.nft /etc/ittickets-gaestenetz.nft
sudo nano /etc/ittickets-gaestenetz.nft
sudo cp server/gaestenetz/ittickets-gaestenetz.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ittickets-gaestenetz
sudo nft list table inet ittickets_gaeste
```

Die Regeln stehen in einer eigenen Tabelle. Docker, Pi-hole und deren Einstellungen bleiben unverändert. Gesperrt sind aus dem Gästenetz auch SSH, Pi-hole und alle anderen Container.

`nftables.service` nicht zusätzlich aktivieren: Dessen Standarddatei löscht beim Start alle Regeln, auch die von Docker.

## 2. Pi mit dem Gästenetz verbinden

Die Verbindung wird mit `autoconnect no` gespeichert: Nach einem Neustart stellt sie nicht NetworkManager her, sondern der Dienst `ittickets-gaeste-verbindung`, und zwar nur, wenn die Firewall steht. Scheitert die Firewall, bleibt das Gästenetz getrennt. Heimnetz und Ticketsystem laufen weiter.

Feste Adresse außerhalb des Bereichs wählen, den die FRITZ!Box im Gästenetz verteilt. `never-default` sorgt dafür, dass der Pi das Heimnetz weiter als Weg ins Internet nutzt.

```sh
sudo nmcli connection add type wifi ifname wlan0 con-name gaeste autoconnect no ssid "NAME DES GAST-WLANS" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "GAST-WLAN-PASSWORT" \
  ipv4.method manual ipv4.addresses 192.168.179.10/24 ipv4.never-default yes \
  ipv4.ignore-auto-dns yes ipv6.method disabled
sudo cp server/gaestenetz/ittickets-gaeste-verbindung.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ittickets-gaeste-verbindung
nmcli connection show --active
```

In der letzten Ausgabe muss `gaeste` stehen. Bei einem LAN-Adapter außerdem mit `nmcli connection show` prüfen, dass es für dessen Anschluss keine zweite Verbindung gibt, sie würde an der Firewall vorbei automatisch starten.

**Schon früher eingerichtet?** Dann einmal `sudo nmcli connection modify gaeste connection.autoconnect no` ausführen und danach die vier Befehle ab `sudo cp`.

Ist `wlan0` bisher mit dem Heimnetz verbunden, zuerst auf LAN-Kabel umstellen, sonst bricht die eigene Verbindung ab.

Damit das Ticketsystem auch startet, wenn das Gäste-WLAN noch nicht steht:

```sh
echo 'net.ipv4.ip_nonlocal_bind = 1' | sudo tee /etc/sysctl.d/60-ittickets.conf
sudo sysctl --system
```

## 3. Ticketsystem freigeben

In `.env` die Zeilen `GAESTE_IP` und `COMPOSE_FILE` aktivieren und die Adresse bei `TICKET_ADRESSEN` ergänzen:

```
TICKET_ADRESSEN=https://192.168.178.10:8443, https://raspberrypi.fritz.box:8443, https://192.168.179.10:8443
GAESTE_IP=192.168.179.10
COMPOSE_FILE=compose.yaml:compose.gaeste.yaml
```

```sh
docker compose up -d
```

## 4. FRITZ!Box

Sind Pi und Gäste beide im Gast-WLAN, muss unter WLAN > Gastzugang die Option aktiv sein, dass Geräte im Gastnetz untereinander kommunizieren dürfen. Damit erreichen sich auch die Geräte der Gäste gegenseitig. Je nach FRITZ!OS heißt die Option etwas anders.

## 5. Prüfen

Mit einem Handy im Gäste-WLAN:

- `https://192.168.179.10:8443` zeigt die Anmeldung.
- `http://192.168.179.10/admin` (Pi-hole) lädt nicht.
- `https://192.168.178.10:8443` lädt nicht.

Einmal auch den Ernstfall prüfen, am besten mit Tastatur und Bildschirm am Pi oder über das Heimnetz:

```sh
echo "fehler" | sudo tee -a /etc/ittickets-gaestenetz.nft
sudo reboot
# danach:
nmcli connection show --active            # "gaeste" darf nicht dabei sein
sudo sed -i '$d' /etc/ittickets-gaestenetz.nft
sudo systemctl start ittickets-gaeste-verbindung
```

Gäste sehen eine Zertifikatswarnung und müssen sie einmal bestätigen. Das gilt hier auch mit installiertem Stammzertifikat, weil bei Aufrufen über eine IP-Adresse immer das Zertifikat der Heimnetz-Adresse ausgeliefert wird.

## Anderer Router

Bei einem Router mit VLANs und eigener Firewall (UniFi, OPNsense) entfallen die Schritte 1, 2 und 4. Dort genügt eine Regel: Gäste-VLAN darf nur TCP 8443 auf der Adresse des Pi erreichen, alles andere ins Heimnetz bleibt gesperrt.
