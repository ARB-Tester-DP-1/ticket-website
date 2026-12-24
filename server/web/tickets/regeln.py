"""Feste Werte und Pruefung von Eingaben."""
import re

STATUS = ("offen", "in Arbeit", "wartet auf Rückmeldung", "erledigt")
PRIORITAETEN = ("niedrig", "normal", "hoch", "dringend")
DESIGNS = {
    "xp": "Windows XP",
    "win95": "Windows 95",
    "blau": "Verwaltung blau",
    "schlicht": "Schlicht",
}
MAX_BILDER = 5
MAX_BILD_BYTES = 5 * 1024 * 1024
MIN_PASSWORT = 10
MAX_PASSWORT = 200


class Eingabefehler(ValueError):
    """Meldung wird dem Nutzer angezeigt."""


def text(formular, feld, name, maximum, pflicht=True):
    wert = formular.get(feld, "").replace("\r\n", "\n").strip()
    if pflicht and not wert:
        raise Eingabefehler(f"{name}: Bitte ausfüllen.")
    if len(wert) > maximum:
        raise Eingabefehler(f"{name}: Höchstens {maximum} Zeichen.")
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", wert):
        raise Eingabefehler(f"{name}: Enthält unzulässige Zeichen.")
    return wert


def zeile(formular, feld, name, maximum):
    wert = text(formular, feld, name, maximum)
    if "\n" in wert:
        raise Eingabefehler(f"{name}: Nur eine Zeile erlaubt.")
    return wert


def auswahl(formular, feld, name, erlaubt):
    wert = formular.get(feld, "")
    if wert not in erlaubt:
        raise Eingabefehler(f"{name}: Bitte einen Eintrag auswählen.")
    return wert


def anmeldename(wert):
    wert = wert.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{2,30}", wert):
        raise Eingabefehler(
            "Anmeldename: 2 bis 30 Zeichen, nur a-z, 0-9, Punkt, Binde- und Unterstrich."
        )
    return wert


def neues_passwort(wert, name):
    if len(wert) < MIN_PASSWORT:
        raise Eingabefehler(f"Neues Passwort: Mindestens {MIN_PASSWORT} Zeichen.")
    if len(wert) > MAX_PASSWORT:
        raise Eingabefehler(f"Neues Passwort: Höchstens {MAX_PASSWORT} Zeichen.")
    if name and name.lower() in wert.lower():
        raise Eingabefehler("Neues Passwort: Darf den Anmeldenamen nicht enthalten.")
    if len(set(wert)) < 5:
        raise Eingabefehler("Neues Passwort: Bitte mehr unterschiedliche Zeichen verwenden.")
    return wert
