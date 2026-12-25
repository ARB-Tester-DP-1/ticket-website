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
# JPEG mit mehreren Durchgaengen: Dafuer haelt libjpeg trotz Verkleinern das ganze Bild im Speicher
MAX_PIXEL_DURCHGAENGE = 25_000_000
# Was nach dem Verkleinern tatsaechlich geladen wird, 4 Byte je Bildpunkt
MAX_PIXEL_GELADEN = 36_000_000
Image.MAX_IMAGE_PIXELS = None  # eigene Grenzen, siehe oben
_nacheinander = threading.Lock()  # schont den Arbeitsspeicher des Pi


def ordner():
    return Path(current_app.config["DATEN"]) / "bilder"


def _anzeigename(name, endung):
    name = re.split(r"[/\\]", name or "")[-1]
    stamm = re.sub(r"[^\w .()-]", "", name.rsplit(".", 1)[0]).strip(" .")[:80]
    return (stamm or "bild") + endung


def _mehrere_durchgaenge(roh):
    """Progressiv, oder der erste Durchgang enthaelt nicht alle Farben. Pillow nennt nur das erste."""
    pos, farben = 2, 0
    while pos + 10 <= len(roh):
        marke = roh[pos + 1]
        if roh[pos] != 0xFF or marke == 0xFF:
            pos += 1
        elif marke == 0xDA:
            return roh[pos + 4] < farben
        elif marke in (0xC2, 0xC6, 0xCA, 0xCE):
            return True
        elif marke <= 0x01 or 0xD0 <= marke <= 0xD8:
            pos += 2  # ohne Laenge
        else:
            if 0xC0 <= marke <= 0xCF and marke not in (0xC4, 0xC8, 0xCC):
                farben = roh[pos + 9]
            pos += 2 + int.from_bytes(roh[pos + 2:pos + 4], "big")
    return True


def _umwandeln(roh, name):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with Image.open(io.BytesIO(roh), formats=list(TYPEN)) as bild:
                # MPO: JPEG mit weiteren Bildern dahinter, etwa einer Vorschau. Nur das erste zaehlt.
                art = "JPEG" if bild.format == "MPO" else bild.format
                breite, hoehe = bild.size
                grenze = MAX_PIXEL[art]
                if art == "JPEG":
                    if _mehrere_durchgaenge(roh):
                        grenze = MAX_PIXEL_DURCHGAENGE
                    # Seitenverhaeltnis beibehalten, sonst bleiben sehr schmale Bilder in voller Groesse
                    lang = max(breite, hoehe)
                    bild.draft("RGB", (max(1, breite * MAX_KANTE // lang), max(1, hoehe * MAX_KANTE // lang)))
                if breite * hoehe > grenze or bild.width * bild.height > MAX_PIXEL_GELADEN:
                    raise Eingabefehler(f"{name}: Das Bild hat zu viele Bildpunkte.")
                # Erst verkleinern, dann drehen: exif_transpose legt eine Kopie an
                bild.thumbnail((MAX_KANTE, MAX_KANTE))
                neu = ImageOps.exif_transpose(bild)
                durchsichtig = art != "JPEG" and (
                    neu.mode in ("RGBA", "LA", "PA") or "transparency" in neu.info)
                neu = neu.convert("RGBA" if durchsichtig else "RGB")
                farbprofil = neu.info.get("icc_profile") if art == "JPEG" and bild.mode == "RGB" else None
                neu.info = {}
            del bild  # gibt die Puffer des Originals frei, das Speichern braucht selbst viel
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
