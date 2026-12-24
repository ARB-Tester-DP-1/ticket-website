"""Pruefung und Ablage hochgeladener Bilder.

Jedes Bild wird geoeffnet und neu gespeichert. Damit landen nur echte Bilder auf der
Platte, und Zusatzdaten wie der Aufnahmeort sind entfernt."""
import io
import re
import secrets
import threading
import warnings
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps

from .regeln import MAX_BILD_BYTES, MAX_BILDER, Eingabefehler

TYPEN = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}
MAX_KANTE = 3000
# JPEG laesst sich verkleinert dekodieren, die anderen Formate brauchen vollen Speicher
MAX_PIXEL = {"JPEG": 120_000_000, "PNG": 25_000_000, "WEBP": 25_000_000}
Image.MAX_IMAGE_PIXELS = None  # eigene Grenzen, siehe oben
_nacheinander = threading.Lock()  # schont den Arbeitsspeicher des Pi


def ordner():
    return Path(current_app.config["DATEN"]) / "bilder"


def _anzeigename(name, endung):
    name = re.split(r"[/\\]", name or "")[-1]
    stamm = re.sub(r"[^\w .()-]", "", name.rsplit(".", 1)[0]).strip(" .")[:80]
    return (stamm or "bild") + endung


def _umwandeln(roh, name):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with Image.open(io.BytesIO(roh), formats=list(TYPEN)) as bild:
                art = bild.format
                breite, hoehe = bild.size
                if breite * hoehe > MAX_PIXEL[art]:
                    raise Eingabefehler(f"{name}: Das Bild hat zu viele Bildpunkte.")
                if art == "JPEG":
                    bild.draft("RGB", (MAX_KANTE, MAX_KANTE))
                neu = ImageOps.exif_transpose(bild)
                neu.thumbnail((MAX_KANTE, MAX_KANTE))
                durchsichtig = art != "JPEG" and (
                    neu.mode in ("RGBA", "LA", "PA") or "transparency" in neu.info)
                neu = neu.convert("RGBA" if durchsichtig else "RGB")
                farbprofil = neu.info.get("icc_profile") if art == "JPEG" and bild.mode == "RGB" else None
                neu.info = {}
                aus = io.BytesIO()
                extra = {"icc_profile": farbprofil} if farbprofil else {}
                neu.save(aus, art, **({"quality": 85} if art != "PNG" else {}), **extra)
                return art, aus.getvalue()
    except Eingabefehler:
        raise
    except Exception as f:  # Pillow wirft bei defekten Dateien sehr unterschiedliche Fehler
        raise Eingabefehler(f"{name}: Kein gültiges Bild. Erlaubt sind JPG, PNG und WebP.") from f


def annehmen(dateien):
    """Prueft alle Dateien, speichert sie und liefert die Angaben fuer die Datenbank."""
    dateien = [d for d in dateien if d and d.filename]
    if len(dateien) > MAX_BILDER:
        raise Eingabefehler(f"Bilder: Höchstens {MAX_BILDER} je Beitrag.")
    fertig = []
    for datei in dateien:
        name = _anzeigename(datei.filename, "")
        roh = datei.stream.read(MAX_BILD_BYTES + 1)
        if len(roh) > MAX_BILD_BYTES:
            raise Eingabefehler(f"{name}: Größer als 5 MB.")
        with _nacheinander:
            art, inhalt = _umwandeln(roh, name)
        typ, endung = TYPEN[art]
        fertig.append({"dateiname": _anzeigename(datei.filename, endung), "typ": typ,
                       "speichername": secrets.token_hex(16) + endung, "inhalt": inhalt})
    gespeichert = []
    try:
        for b in fertig:
            gespeichert.append(b)
            (ordner() / b["speichername"]).write_bytes(b["inhalt"])
            b["groesse"] = len(b.pop("inhalt"))
    except OSError:
        verwerfen(gespeichert)
        raise
    return fertig


def verwerfen(bilder):
    for b in bilder:
        (ordner() / b["speichername"]).unlink(missing_ok=True)
