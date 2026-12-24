"""Sicherung und Wiederherstellung, wenn schon etwas kaputt ist."""
import io
import os
import sqlite3
import subprocess
import sys
import tarfile
from pathlib import Path

from .test_rechte import png

WEB = Path(__file__).parents[1]


def flask(daten, *befehl, eingabe=b""):
    """Wie auf dem Pi: jeder Befehl ist ein eigener Prozess und laedt die Anwendung neu."""
    umgebung = os.environ | {"FLASK_APP": "tickets", "TICKETS_DATEN": str(daten)}
    return subprocess.run([sys.executable, "-m", "flask", *befehl], cwd=WEB, env=umgebung,
                          input=eingabe, capture_output=True, timeout=60)


def mit_bildern(app, anna, ticket):
    """Haengt zwei Bilder an und liefert den Datenordner und die Bilddateien."""
    anna.post(f"/tickets/{ticket}/antwort",
              {"text": "Mit Bildern", "bilder": [(png(), "a.png"), (png(), "b.png")]})
    daten = Path(app.config["DATEN"])
    bilder = sorted((daten / "bilder").iterdir())
    assert len(bilder) == 2
    return daten, bilder


def zeilen(daten, abfrage):
    con = sqlite3.connect(daten / "tickets.sqlite3")
    try:
        return con.execute(abfrage).fetchall()
    finally:
        con.close()


def test_wiederherstellen_mit_defekter_datenbank(app, anna, ticket):
    daten, bilder = mit_bildern(app, anna, ticket)
    sicherung = flask(daten, "sicherung")
    assert sicherung.returncode == 0, sicherung.stderr
    datenbank = daten / "tickets.sqlite3"
    defekt = b"defekt!!" * 512 + datenbank.read_bytes()[4096:]
    datenbank.write_bytes(defekt)
    bilder[0].unlink()

    ergebnis = flask(daten, "wiederherstellen", eingabe=sicherung.stdout)
    assert ergebnis.returncode == 0, ergebnis.stderr.decode()
    assert "1 Tickets wiederhergestellt" in ergebnis.stdout.decode()
    assert zeilen(daten, "SELECT text FROM kommentare") == [("Mit Bildern",)]
    assert sorted((daten / "bilder").iterdir()) == bilder
    # Der defekte Stand bleibt unveraendert liegen
    alt, = daten.glob("vorher-*")
    assert (alt / "tickets.sqlite3").read_bytes() == defekt


def test_defekte_datenbank_faellt_sonst_weiter_auf(app, anna, ticket):
    daten = Path(app.config["DATEN"])
    (daten / "tickets.sqlite3").write_bytes(b"defekt!!" * 1024)
    ergebnis = flask(daten, "sicherung")
    assert ergebnis.returncode != 0 and b"not a database" in ergebnis.stderr


def test_wiederherstellen_in_leeren_ordner(app, anna, ticket, tmp_path):
    """Neue SD-Karte: Es gibt noch gar keine Daten."""
    daten, _ = mit_bildern(app, anna, ticket)
    sicherung = flask(daten, "sicherung").stdout
    neu = tmp_path / "neu"
    ergebnis = flask(neu, "wiederherstellen", eingabe=sicherung)
    assert ergebnis.returncode == 0, ergebnis.stderr.decode()
    assert zeilen(neu, "SELECT count(*) FROM anhaenge") == [(2,)]


def test_fehlende_bilddatei_blockiert_die_sicherung_nicht(app, anna, ticket):
    daten, bilder = mit_bildern(app, anna, ticket)
    bilder[0].unlink()

    sicherung = flask(daten, "sicherung")
    assert sicherung.returncode == 0, sicherung.stderr.decode()
    assert bilder[0].name in sicherung.stderr.decode()
    with tarfile.open(fileobj=io.BytesIO(sicherung.stdout)) as tar:
        namen = tar.getnames()
    assert "tickets.sqlite3" in namen and f"bilder/{bilder[1].name}" in namen

    ergebnis = flask(daten, "wiederherstellen", eingabe=sicherung.stdout)
    assert ergebnis.returncode == 0, ergebnis.stderr.decode()
    assert "1 Bilddatei fehlte schon beim Sichern" in ergebnis.stdout.decode()
    assert zeilen(daten, "SELECT count(*) FROM anhaenge") == [(2,)]
    assert [b.name for b in (daten / "bilder").iterdir()] == [bilder[1].name]


def test_unvollstaendige_sicherung_wird_weiter_abgelehnt(app, anna, ticket):
    """Fehlt ein Bild, ohne dass es beim Sichern gemeldet wurde, ist die Datei beschaedigt."""
    daten, bilder = mit_bildern(app, anna, ticket)
    aus = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(flask(daten, "sicherung").stdout)) as tar, \
            tarfile.open(fileobj=aus, mode="w:gz") as neu:
        for teil in tar:
            if not teil.name.endswith(bilder[0].name):
                neu.addfile(teil, tar.extractfile(teil))
    ergebnis = flask(daten, "wiederherstellen", eingabe=aus.getvalue())
    assert ergebnis.returncode == 1 and "unvollständig" in ergebnis.stderr.decode()
    assert not list(daten.glob("vorher-*"))
