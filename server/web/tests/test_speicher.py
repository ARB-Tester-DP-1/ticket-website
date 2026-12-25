"""Arbeitsspeicher beim Umwandeln von Bildern, gemessen in einem eigenen Prozess."""
import subprocess
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).parents[1]
# Python mit der Anwendung braucht etwa 100 MB, das Umwandeln darf hoechstens 350 MB dazu nehmen.
# Passt mit gunicorn und den Zwischendateien in die Grenze von app in compose.yaml.
GRENZE_MB = 450

ERZEUGEN = """
import sys
from PIL import Image
breite, hoehe, modus, drehen, art = sys.argv[2:]
exif = Image.Exif()
if drehen == "1":
    exif[0x0112] = 6
bild = Image.linear_gradient("L").resize((int(breite), int(hoehe))).convert(modus)
bild.save(sys.argv[1], "JPEG", quality=30, subsampling=0, exif=exif, progressive=art == "progressiv")
if art == "getrennt":
    # Kein progressives Bild, aber je Farbe ein eigener Durchgang. Es genuegt der Kopf des
    # ersten Durchgangs, der statt drei Farben nur eine nennt: danach liest libjpeg das Bild
    # genauso ein wie eine vollstaendige Datei dieser Art.
    roh = open(sys.argv[1], "rb").read()
    ab = roh.index(b"\\xff\\xda")
    kopf = b"\\xff\\xda\\x00\\x08\\x01" + roh[ab + 5:ab + 7] + b"\\x00\\x3f\\x00"
    open(sys.argv[1], "wb").write(roh[:ab] + kopf + roh[ab + 14:])
"""

UMWANDELN = """
import resource, sys
from tickets.bilder import _umwandeln
from tickets.regeln import Eingabefehler
try:
    _umwandeln(open(sys.argv[1], "rb").read(), "bild")
    ergebnis = "angenommen"
except Eingabefehler as f:
    ergebnis = "abgelehnt: " + str(f)
print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, ergebnis)
"""


def python(code, *angaben):
    # Ueber sh: Ein Kindprozess erbt in ru_maxrss sonst den Hoechstwert von pytest
    return subprocess.run(["sh", "-c", '"$@"; exit $?', "sh", sys.executable, "-c", code, *angaben],
                          cwd=WEB, capture_output=True, text=True, timeout=60, check=True).stdout


@pytest.mark.parametrize("breite, hoehe, modus, drehen, art, erwartet", [
    (12000, 9990, "RGB", 0, "normal", "angenommen"),
    (65000, 1840, "RGB", 1, "normal", "angenommen"),
    (5999, 5999, "RGB", 1, "normal", "angenommen"),       # draft() verkleinert hier nicht
    (12000, 9990, "RGB", 0, "progressiv", "abgelehnt"),
    (5000, 5000, "CMYK", 1, "progressiv", "angenommen"),  # genau an der Grenze
    (12000, 9990, "RGB", 0, "getrennt", "abgelehnt"),     # braucht so viel wie ein progressives
])
def test_grosse_jpegs_sprengen_den_speicher_nicht(tmp_path, breite, hoehe, modus, drehen, art, erwartet):
    datei = tmp_path / "bild.jpg"
    python(ERZEUGEN, str(datei), str(breite), str(hoehe), modus, str(drehen), art)
    assert datei.stat().st_size < 5 * 1024 * 1024  # sonst kaeme es gar nicht bis hierher
    speicher, ergebnis = python(UMWANDELN, str(datei)).split(" ", 1)
    print(f"{breite} x {hoehe} {modus} {art}: {speicher} MB, {ergebnis.strip()}")
    assert int(speicher) < GRENZE_MB
    assert ergebnis.startswith(erwartet)
    if erwartet == "abgelehnt":
        assert "zu viele Bildpunkte" in ergebnis
