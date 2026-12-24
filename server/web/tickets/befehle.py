"""Befehle fuer den Betrieb: flask admin-anlegen, passwort-zuruecksetzen, zwei-faktor-entfernen, testdaten,
sicherung, wiederherstellen."""
import io
import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from . import zweifaktor
from .anmeldung import hasher, startpasswort
from .db import datenbankpfad, db, eine, jetzt, transaktion
from .regeln import Eingabefehler, anmeldename


def _anlegen(con, name, anzeige, rolle):
    passwort = startpasswort()
    nr = con.execute("""INSERT INTO nutzer (anmeldename, anzeigename, passwort_hash, rolle, erstellt_am)
                        VALUES (?, ?, ?, ?, ?)""",
                     (name, anzeige, hasher.hash(passwort), rolle, jetzt())).lastrowid
    return nr, passwort


def registrieren(app):
    for befehl in (admin_anlegen, passwort_zuruecksetzen, zwei_faktor_entfernen, testdaten, sicherung, wiederherstellen):
        app.cli.add_command(befehl)


@click.command("admin-anlegen")
@with_appcontext
@click.argument("name")
@click.argument("anzeigename", required=False)
def admin_anlegen(name, anzeigename):
    """Legt ein Admin-Konto mit zufaelligem Startpasswort an."""
    try:
        name = anmeldename(name)
        _, passwort = _anlegen(db(), name, (anzeigename or name).strip()[:50], "admin")
    except Eingabefehler as f:
        raise click.ClickException(str(f)) from f
    except sqlite3.IntegrityError as f:
        raise click.ClickException("Dieser Anmeldename ist bereits vergeben.") from f
    click.echo(f"Anmeldename:   {name}\nStartpasswort: {passwort}\n"
               "Das Passwort muss bei der ersten Anmeldung geändert werden.")


@click.command("passwort-zuruecksetzen")
@with_appcontext
@click.argument("name")
def passwort_zuruecksetzen(name):
    """Setzt ein neues Startpasswort, z. B. fuer einen ausgesperrten Admin."""
    n = eine("SELECT id, anmeldename, aktiv FROM nutzer WHERE anmeldename = ?", name.strip().lower())
    if n is None:
        raise click.ClickException("Diesen Anmeldenamen gibt es nicht.")
    passwort = startpasswort()
    neuer_hash = hasher.hash(passwort)
    with transaktion() as con:
        con.execute("UPDATE nutzer SET passwort_hash = ?, passwort_aendern = 1, aktiv = 1 WHERE id = ?",
                    (neuer_hash, n["id"]))
        con.execute("DELETE FROM sitzungen WHERE nutzer_id = ?", (n["id"],))
        con.execute("DELETE FROM anmeldung_offen WHERE nutzer_id = ?", (n["id"],))
        con.execute("DELETE FROM anmeldeversuche WHERE anmeldename = ?", (n["anmeldename"],))
    click.echo(f"Neues Startpasswort für {n['anmeldename']}: {passwort}")
    if not n["aktiv"]:
        click.echo("ACHTUNG: Das Konto war deaktiviert und ist jetzt wieder aktiv. "
                   "Soll es gesperrt bleiben, unter \"Nutzer\" wieder deaktivieren.")


@click.command("zwei-faktor-entfernen")
@with_appcontext
@click.argument("name")
def zwei_faktor_entfernen(name):
    """Fuer einen Admin, der Handy und Ersatzcodes verloren hat."""
    n = eine("SELECT id, anmeldename FROM nutzer WHERE anmeldename = ?", name.strip().lower())
    if n is None:
        raise click.ClickException("Diesen Anmeldenamen gibt es nicht.")
    with transaktion() as con:
        zweifaktor.entfernen(con, n["id"])
        con.execute("DELETE FROM sitzungen WHERE nutzer_id = ?", (n["id"],))
    click.echo(f"Zwei-Faktor-Anmeldung für {n['anmeldename']} entfernt.")


TESTTICKETS = [
    # Ersteller, Titel, Beschreibung, Kategorie, Prioritaet, Status, Alter in Tagen, Beitraege
    ("maria", "Tablet verbindet sich nicht mit dem Drucker", "Beim Drucken erscheint: Drucker nicht gefunden.",
     "Drucker", "normal", "erledigt", 26, [("admin", "Der Drucker hatte eine neue Adresse. Ist angepasst.")]),
    ("maria", "E-Mail-Konto auf neuem Handy einrichten", "Das alte Handy ist noch da.",
     "Sonstiges", "normal", "wartet auf Rückmeldung", 12, [("admin", "Wann hast du Zeit? Dauert 10 Minuten.")]),
    ("peter", "Neue Lampe im Flur einbinden", "Sie soll abends automatisch angehen.",
     "Smart Home", "niedrig", "in Arbeit", 9, []),
    ("maria", "Laptop startet sehr langsam", "Dauert mehrere Minuten, bis der Desktop erscheint.",
     "Computer", "normal", "in Arbeit", 6, [("admin", "Ich sehe ihn mir am Wochenende an.")]),
    ("anna", "Fernseher findet Mediathek nicht",
     "Seit gestern zeigt der Fernseher beim Öffnen der Mediathek \"Keine Verbindung\". Netflix geht noch.",
     "Smart Home", "hoch", "wartet auf Rückmeldung", 4,
     [("admin", "Ich habe die App aktualisiert. Bitte den Fernseher ausschalten und neu starten."),
      ("anna", "Hat kurz funktioniert, jetzt kommt die Meldung wieder."),
      ("admin", "Tritt es auch bei der ZDF-App auf oder nur bei der ARD?")]),
    ("peter", "Drucker zieht kein Papier ein", "Fach ist voll, trotzdem kommt die Meldung \"Papier einlegen\".",
     "Drucker", "normal", "offen", 2, []),
    ("anna", "WLAN im Gästezimmer bricht ab", "Alle paar Minuten ist die Verbindung weg, am Handy und am Laptop.",
     "Netzwerk", "dringend", "offen", 0.2, []),
]


@click.command("testdaten")
@with_appcontext
def testdaten():
    """Fuellt eine leere Datenbank mit Beispielen. Nicht fuer den echten Betrieb."""
    if eine("SELECT 1 FROM nutzer") or eine("SELECT 1 FROM tickets"):
        raise click.ClickException("Die Datenbank enthält bereits Daten. Es wurde nichts geändert.")
    zugaenge = []
    with transaktion() as con:
        ids = {}
        for name, anzeige, rolle in (("admin", "Admin", "admin"), ("anna", "Anna", "nutzer"),
                                     ("maria", "Maria", "nutzer"), ("peter", "Peter", "nutzer")):
            ids[name], passwort = _anlegen(con, name, anzeige, rolle)
            zugaenge.append((name, passwort))
        kategorien = dict(con.execute("SELECT name, id FROM kategorien").fetchall())
        for wer, titel, text, kategorie, prio, status, alter, beitraege in TESTTICKETS:
            start = -timedelta(days=alter)
            schritt = timedelta(days=alter / (len(beitraege) + 2))
            nr = con.execute(
                """INSERT INTO tickets (titel, beschreibung, kategorie_id, prioritaet, status, ersteller_id,
                       erstellt_am, geaendert_am) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (titel, text, kategorien[kategorie], prio, status, ids[wer], jetzt(start), jetzt(start))).lastrowid
            zeit = start
            for autor, inhalt in beitraege:
                zeit += schritt
                con.execute("INSERT INTO kommentare (ticket_id, autor_id, text, erstellt_am) VALUES (?, ?, ?, ?)",
                            (nr, ids[autor], inhalt, jetzt(zeit)))
            if status != "offen":
                zeit += schritt / 2
                con.execute("""INSERT INTO aenderungen (ticket_id, nutzer_id, feld, alt, neu, erstellt_am)
                               VALUES (?, ?, 'Status', 'offen', ?, ?)""", (nr, ids["admin"], status, jetzt(zeit)))
            con.execute("UPDATE tickets SET geaendert_am = ? WHERE id = ?", (jetzt(zeit), nr))
            if titel.startswith("Fernseher"):
                con.execute("INSERT INTO interne_notizen (ticket_id, autor_id, text, erstellt_am) VALUES (?, ?, ?, ?)",
                            (nr, ids["admin"], "TV hängt noch am alten WLAN-Namen.", jetzt(zeit)))
    click.echo("Testdaten angelegt. Zufällige Startpasswörter (werden nur jetzt angezeigt):")
    for name, passwort in zugaenge:
        click.echo(f"  {name:<8} {passwort}")


# Liste in der Sicherung: Bilder, deren Datei schon beim Sichern fehlte
FEHLLISTE = "fehlende-bilder.txt"


@click.command("sicherung")
@with_appcontext
def sicherung():
    """Schreibt Datenbank und Bilder als tar.gz auf die Standardausgabe."""
    if sys.stdout.isatty():
        raise click.ClickException("Bitte in eine Datei umleiten.")
    with tempfile.TemporaryDirectory(dir=current_app.config["DATEN"]) as tmp:
        kopie = Path(tmp) / "tickets.sqlite3"
        ziel = sqlite3.connect(kopie)
        try:
            db().backup(ziel)  # stimmiger Stand auch im laufenden Betrieb
            ziel.execute("PRAGMA journal_mode = DELETE")
            # Anmeldungen gehoeren nicht in eine Sicherung
            for tabelle in ("sitzungen", "anmeldung_offen", "geraete"):
                ziel.execute(f"DELETE FROM {tabelle}")
            ziel.commit()
            namen = [z[0] for z in ziel.execute("SELECT speichername FROM anhaenge")]
        finally:
            ziel.close()
        with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as tar:
            tar.add(kopie, "tickets.sqlite3")
            fehlend = []
            for name in namen:
                try:
                    tar.add(datenbankpfad().parent / "bilder" / name, f"bilder/{name}")
                except FileNotFoundError:
                    fehlend.append(name)
                    click.echo(f"Warnung: Die Bilddatei {name} fehlt und ist nicht in der Sicherung.", err=True)
            if fehlend:
                liste = "\n".join(fehlend).encode()
                eintrag = tarfile.TarInfo(FEHLLISTE)
                eintrag.size = len(liste)
                tar.addfile(eintrag, io.BytesIO(liste))


@click.command("wiederherstellen")
@with_appcontext
def wiederherstellen():
    """Liest eine Sicherung von der Standardeingabe. Die Anwendung muss gestoppt sein."""
    daten = Path(current_app.config["DATEN"])
    daten.mkdir(parents=True, exist_ok=True)
    neu = Path(tempfile.mkdtemp(prefix="neu-", dir=daten))
    try:
        try:
            with tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz") as tar:
                tar.extractall(neu, filter="data")
            con = sqlite3.connect(neu / "tickets.sqlite3")
            try:
                geprueft = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                namen = [z[0] for z in con.execute("SELECT speichername FROM anhaenge")]
                anzahl = con.execute("SELECT count(*) FROM tickets").fetchone()[0]
            finally:
                con.close()
            liste = neu / FEHLLISTE
            bekannt = set(liste.read_text("utf-8").split()) if liste.is_file() else set()
        except (tarfile.TarError, sqlite3.Error, OSError, EOFError) as f:
            raise click.ClickException(f"Keine gültige Sicherung, es wurde nichts geändert: {f}") from f
        (neu / "bilder").mkdir(exist_ok=True)
        fehlend = {n for n in namen if not (neu / "bilder" / n).is_file()}
        # Nur Bilder, die schon beim Sichern fehlten, duerfen fehlen
        if not geprueft or fehlend - bekannt:
            raise click.ClickException("Die Sicherung ist unvollständig. Es wurde nichts geändert.")
        # Bisherigen Stand aufheben statt loeschen
        alt = daten / f"vorher-{datetime.now():%Y%m%d-%H%M%S}"
        alt.mkdir()
        for name in ("tickets.sqlite3", "tickets.sqlite3-wal", "tickets.sqlite3-shm", "bilder"):
            if (daten / name).exists():
                os.replace(daten / name, alt / name)
        for name in ("tickets.sqlite3", "bilder"):
            os.replace(neu / name, daten / name)
        click.echo(f"{anzahl} Tickets wiederhergestellt. Der bisherige Stand liegt im Ordner {alt.name}.")
        if fehlend:
            click.echo(f"Hinweis: {len(fehlend)} Bilddatei{'en fehlten' if len(fehlend) > 1 else ' fehlte'} "
                       "schon beim Sichern. Die Tickets sind vollständig, diese Bilder nicht.")
    finally:
        shutil.rmtree(neu, ignore_errors=True)
