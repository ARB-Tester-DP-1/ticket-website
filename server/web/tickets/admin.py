"""Verwaltung von Nutzern und Kategorien. Nur fuer Admins."""
import sqlite3

from flask import Blueprint, abort, g, redirect, render_template, request, url_for

from . import zweifaktor
from .anmeldung import hasher, ist_admin, melden, startpasswort
from .db import alle, db, eine, jetzt, transaktion
from .regeln import Eingabefehler, anmeldename, auswahl, zeile

bp = Blueprint("admin", __name__, url_prefix="/admin")
ROLLEN = {"nutzer": "Nutzer", "admin": "Admin"}


@bp.before_request
def nur_admin():
    if not ist_admin():
        abort(403)


@bp.get("/nutzer")
def nutzer():
    return render_template("nutzer.html", ROLLEN=ROLLEN, liste=alle(
        """SELECT n.*, (SELECT count(*) FROM tickets t WHERE t.ersteller_id = n.id) AS tickets
           FROM nutzer n ORDER BY n.aktiv DESC, klein(n.anzeigename)"""))


@bp.route("/nutzer/neu", methods=["GET", "POST"])
def nutzer_neu():
    fehler = ""
    if request.method == "POST":
        try:
            name = anmeldename(request.form.get("anmeldename", ""))
            anzeige = zeile(request.form, "anzeigename", "Name", 50)
            rolle = auswahl(request.form, "rolle", "Rolle", ROLLEN)
            passwort = startpasswort()
            try:
                db().execute(
                    """INSERT INTO nutzer (anmeldename, anzeigename, passwort_hash, rolle, erstellt_am)
                       VALUES (?, ?, ?, ?, ?)""", (name, anzeige, hasher.hash(passwort), rolle, jetzt()))
            except sqlite3.IntegrityError as f:
                raise Eingabefehler("Anmeldename: Bereits vergeben.") from f
            # Direkt anzeigen statt weiterleiten: das Passwort wird nirgends gespeichert
            return render_template("startpasswort.html", name=name, passwort=passwort)
        except Eingabefehler as f:
            fehler = str(f)
    return render_template("nutzer_neu.html", fehler=fehler, ROLLEN=ROLLEN, f=request.form), \
        422 if fehler else 200


def _nutzer(nr):
    n = eine("SELECT * FROM nutzer WHERE id = ?", nr)
    if n is None:
        abort(404)
    return n


@bp.route("/nutzer/<int:nr>", methods=["GET", "POST"])
def nutzer_bearbeiten(nr):
    n, fehler = _nutzer(nr), ""
    if request.method == "POST":
        try:
            anzeige = zeile(request.form, "anzeigename", "Name", 50)
            rolle, aktiv = n["rolle"], n["aktiv"]
            # Das eigene Konto behaelt Rolle und Zugang
            if nr != g.nutzer["id"]:
                rolle = auswahl(request.form, "rolle", "Rolle", ROLLEN)
                aktiv = 1 if request.form.get("aktiv") == "1" else 0
            with transaktion() as con:
                con.execute("UPDATE nutzer SET anzeigename = ?, rolle = ?, aktiv = ? WHERE id = ?",
                            (anzeige, rolle, aktiv, nr))
                # Zwei Admins koennten sich gleichzeitig gegenseitig entmachten
                if not con.execute("SELECT 1 FROM nutzer WHERE rolle = 'admin' AND aktiv = 1").fetchone():
                    raise Eingabefehler("Mindestens ein Admin muss aktiv bleiben.")
                if not aktiv:
                    con.execute("DELETE FROM sitzungen WHERE nutzer_id = ?", (nr,))
                    con.execute("DELETE FROM anmeldung_offen WHERE nutzer_id = ?", (nr,))
            melden("Der Nutzer wurde gespeichert.")
            return redirect(url_for("admin.nutzer"))
        except Eingabefehler as f:
            fehler = str(f)
    return render_template("nutzer_bearbeiten.html", n=n, fehler=fehler, ROLLEN=ROLLEN,
                           zwei_faktor=eine("SELECT 1 FROM zwei_faktor WHERE nutzer_id = ? AND aktiv = 1", nr)), \
        422 if fehler else 200


@bp.post("/nutzer/<int:nr>/startpasswort")
def neues_startpasswort(nr):
    n = _nutzer(nr)
    if nr == g.nutzer["id"]:
        abort(400)  # eigenes Passwort ueber "Passwort aendern"
    passwort = startpasswort()
    neuer_hash = hasher.hash(passwort)
    with transaktion() as con:
        con.execute("UPDATE nutzer SET passwort_hash = ?, passwort_aendern = 1 WHERE id = ?",
                    (neuer_hash, nr))
        con.execute("DELETE FROM sitzungen WHERE nutzer_id = ?", (nr,))
        con.execute("DELETE FROM anmeldung_offen WHERE nutzer_id = ?", (nr,))
        con.execute("DELETE FROM anmeldeversuche WHERE anmeldename = ?", (n["anmeldename"],))
    return render_template("startpasswort.html", name=n["anmeldename"], passwort=passwort)


@bp.post("/nutzer/<int:nr>/zwei-faktor")
def zwei_faktor_entfernen(nr):
    """Fuer Nutzer, die Handy und Ersatzcodes verloren haben."""
    _nutzer(nr)
    if nr == g.nutzer["id"]:
        abort(400)  # eigene nur mit Passwort und Code
    with transaktion() as con:
        zweifaktor.entfernen(con, nr)
        con.execute("DELETE FROM sitzungen WHERE nutzer_id = ?", (nr,))
    melden("Die Zwei-Faktor-Anmeldung des Nutzers wurde entfernt.")
    return redirect(url_for("admin.nutzer_bearbeiten", nr=nr))


@bp.route("/kategorien", methods=["GET", "POST"])
def kategorien():
    fehler = ""
    if request.method == "POST":
        try:
            name = zeile(request.form, "name", "Name", 40)
            try:
                reihenfolge = int(request.form.get("reihenfolge") or 0)
            except ValueError:
                reihenfolge = -1
            if not 0 <= reihenfolge <= 9999:
                raise Eingabefehler("Reihenfolge: Bitte eine Zahl von 0 bis 9999 eingeben.")
            nr = request.form.get("id", type=int)
            aktiv = 1 if request.form.get("aktiv") == "1" else 0
            try:
                with transaktion() as con:
                    if nr is None:
                        con.execute("INSERT INTO kategorien (name, reihenfolge) VALUES (?, ?)",
                                    (name, reihenfolge))
                    elif con.execute("UPDATE kategorien SET name = ?, reihenfolge = ?, aktiv = ? WHERE id = ?",
                                     (name, reihenfolge, aktiv, nr)).rowcount == 0:
                        abort(404)
                    if not con.execute("SELECT 1 FROM kategorien WHERE aktiv = 1").fetchone():
                        raise Eingabefehler("Mindestens eine Kategorie muss aktiv bleiben.")
            except sqlite3.IntegrityError as f:
                raise Eingabefehler("Name: Diese Kategorie gibt es bereits.") from f
            melden("Die Kategorie wurde gespeichert.")
            return redirect(url_for("admin.kategorien"))
        except Eingabefehler as f:
            fehler = str(f)
    return render_template("kategorien.html", fehler=fehler, liste=alle(
        """SELECT k.*, (SELECT count(*) FROM tickets t WHERE t.kategorie_id = k.id) AS tickets
           FROM kategorien k ORDER BY k.reihenfolge, k.name""")), 422 if fehler else 200
