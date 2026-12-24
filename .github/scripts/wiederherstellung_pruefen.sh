#!/bin/bash
# Prüft im laufenden Container, dass nach dem Wiederherstellen Tickets und Bilder wirklich da sind.
# Zerstört dafür die Datenbank. Nur für die CI, nie auf dem Pi aufrufen.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ "${CI:-}" = true ] || { echo "Nur für die CI: Dieses Skript zerstört die Datenbank." >&2; exit 1; }

stand() {  # Tickets, Konten und der Inhalt jedes Bildes
    docker compose exec -T app python - <<'PY'
import hashlib, pathlib, sqlite3
daten = pathlib.Path("/daten")
con = sqlite3.connect(daten / "tickets.sqlite3")
print("Tickets", con.execute("SELECT count(*), group_concat(titel, '|') FROM (SELECT titel FROM tickets ORDER BY id)").fetchone())
print("Konten", con.execute("SELECT count(*) FROM nutzer").fetchone())
for name, groesse in con.execute("SELECT speichername, groesse FROM anhaenge ORDER BY id"):
    inhalt = (daten / "bilder" / name).read_bytes()
    print("Bild", name, len(inhalt) == groesse, hashlib.sha256(inhalt).hexdigest())
PY
}

docker compose exec -T app flask testdaten > /dev/null
docker compose exec -T app python - <<'PY'
import io
from PIL import Image
from werkzeug.datastructures import FileStorage
from tickets import bilder, create_app
from tickets.db import db, jetzt
roh = io.BytesIO()
Image.effect_noise((400, 300), 80).save(roh, "PNG")
roh.seek(0)
with create_app().app_context():
    b, = bilder.annehmen([FileStorage(roh, "ci.png")])
    db().execute("""INSERT INTO anhaenge (ticket_id, dateiname, speichername, typ, groesse, erstellt_am)
                    VALUES (1, ?, ?, ?, ?, ?)""", (b["dateiname"], b["speichername"], b["typ"], b["groesse"], jetzt()))
PY
vorher="$(stand)"
echo "$vorher"
grep -q "^Tickets (7," <<< "$vorher"
grep -q "^Bild .* True " <<< "$vorher"

betrieb/sicherung.sh sicherungen/ci
echo "Datenbank und Bilder zerstören"
docker compose exec -T app sh -c \
    'head -c 65536 /dev/urandom > /daten/tickets.sqlite3; rm -f /daten/bilder/* /daten/tickets.sqlite3-wal'
betrieb/wiederherstellen.sh sicherungen/ci/tickets-*.tar.gz

nachher="$(stand)"
diff <(echo "$vorher") <(echo "$nachher")
echo "Wiederherstellung vollständig"
