"""Anmeldung, Sitzungen, CSRF-Schutz, Passwort und Design."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import (Blueprint, abort, current_app, g, redirect, render_template,
                   request, url_for)

from .db import db, eine, jetzt, transaktion
from .regeln import DESIGNS, MAX_PASSWORT, Eingabefehler, auswahl, neues_passwort

bp = Blueprint("anmeldung", __name__)
hasher = PasswordHasher()
# Wird bei unbekannten Namen geprueft, damit die Antwortzeit nichts verraet
LEERER_HASH = hasher.hash(secrets.token_urlsafe(16))

SITZUNGSDAUER = timedelta(days=14)
SPERRDAUER = timedelta(minutes=15)
VERSUCHE_JE_KONTO = 5   # je Anmeldename und IP-Adresse
VERSUCHE_JE_IP = 20     # ueber alle Namen

# Alles, was hier nicht steht, verlangt eine Anmeldung
OFFEN = {"anmeldung.anmelden", "static", "gesund"}
VOR_PASSWORTWECHSEL = OFFEN | {"anmeldung.passwort", "anmeldung.abmelden"}


def _cookie(name):
    # __Host-: nur ueber HTTPS, nur dieser Host
    return f"__Host-{name}" if current_app.config["SICHERE_COOKIES"] else name


def _cookie_setzen(antwort, name, wert, dauer=None):
    antwort.set_cookie(
        _cookie(name), wert, max_age=dauer, path="/", httponly=True, samesite="Lax",
        secure=current_app.config["SICHERE_COOKIES"],
    )


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def startpasswort():
    """12 Zeichen ohne leicht verwechselbare, etwa 59 Bit."""
    zeichen = "abcdefghijkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(zeichen) for _ in range(4)) for _ in range(3))


def pruefen():
    """Laeuft vor jeder Anfrage: Sitzung laden, Anmeldung und CSRF-Token pruefen."""
    if request.endpoint == "static":
        return None
    g.nutzer = None
    token = request.cookies.get(_cookie("sitzung"), "")
    if token:
        zeile = eine(
            """SELECT s.token_hash, s.csrf_token, n.id, n.anmeldename, n.anzeigename, n.rolle,
                      n.passwort_aendern, n.design
               FROM sitzungen s JOIN nutzer n ON n.id = s.nutzer_id
               WHERE s.token_hash = ? AND s.laeuft_ab_am > ? AND n.aktiv = 1""",
            _hash(token), jetzt(),
        )
        if zeile:
            g.nutzer = zeile
            g.csrf = zeile["csrf_token"]
    if g.nutzer is None:
        # Vor der Anmeldung: Token im Cookie muss dem Token im Formular entsprechen
        g.csrf = request.cookies.get(_cookie("vorab"), "")

    if g.nutzer is None and request.endpoint not in OFFEN:
        return redirect(url_for("anmeldung.anmelden"))
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        herkunft = request.headers.get("Origin")
        if herkunft is not None and urlsplit(herkunft).netloc != request.host:
            abort(400)
        gesendet = request.form.get("csrf", "")
        if not g.csrf or not hmac.compare_digest(gesendet.encode(), g.csrf.encode()):
            abort(400)
    if g.nutzer and g.nutzer["passwort_aendern"] and request.endpoint not in VOR_PASSWORTWECHSEL:
        return redirect(url_for("anmeldung.passwort"))
    return None


def ist_admin():
    return g.nutzer is not None and g.nutzer["rolle"] == "admin"


def melden(text):
    """Meldung fuer die naechste Seite dieser Sitzung."""
    db().execute("UPDATE sitzungen SET meldung = ? WHERE token_hash = ?",
                 (text, g.nutzer["token_hash"]))


def meldung_abholen():
    if "meldung" not in g:
        zeile = eine("SELECT meldung FROM sitzungen WHERE token_hash = ?", g.nutzer["token_hash"])
        g.meldung = zeile["meldung"] if zeile else ""
        if g.meldung:
            melden("")
    return g.meldung


def aktuelles_design():
    nutzer = g.get("nutzer")
    wert = nutzer["design"] if nutzer else request.cookies.get(_cookie("design"), "")
    return wert if wert in DESIGNS else "xp"


def _sitzung_beginnen(nutzer_id):
    token = secrets.token_urlsafe(32)
    with transaktion() as con:
        con.execute("DELETE FROM sitzungen WHERE laeuft_ab_am <= ?", (jetzt(),))
        con.execute(
            """INSERT INTO sitzungen (token_hash, nutzer_id, csrf_token, erstellt_am, laeuft_ab_am)
               VALUES (?, ?, ?, ?, ?)""",
            (_hash(token), nutzer_id, secrets.token_urlsafe(32), jetzt(), jetzt(SITZUNGSDAUER)),
        )
    return token


def _versuch_buchen(name, ip):
    """Bucht den Versuch vor der Pruefung, damit parallele Anfragen mitzaehlen.
    Liefert False, wenn gesperrt ist."""
    with transaktion() as con:
        con.execute("DELETE FROM anmeldeversuche WHERE zeitpunkt <= ?", (jetzt(-SPERRDAUER),))
        zeile = con.execute(
            """SELECT count(*) AS je_ip, coalesce(sum(anmeldename = ?), 0) AS je_konto
               FROM anmeldeversuche WHERE ip = ?""", (name, ip)).fetchone()
        if zeile["je_konto"] >= VERSUCHE_JE_KONTO or zeile["je_ip"] >= VERSUCHE_JE_IP:
            return False
        con.execute("INSERT INTO anmeldeversuche (anmeldename, ip, zeitpunkt) VALUES (?, ?, ?)",
                    (name, ip, jetzt()))
    return True


def passwort_stimmt(gespeichert, eingabe):
    try:
        return hasher.verify(gespeichert, eingabe[:MAX_PASSWORT + 1])
    except (VerificationError, InvalidHashError):
        return False


@bp.route("/anmelden", methods=["GET", "POST"])
def anmelden():
    if g.nutzer:
        return redirect(url_for("tickets.liste"))
    fehler, code, name = "", 200, ""
    if request.method == "POST":
        name = request.form.get("anmeldename", "").strip().lower()[:100]
        ip = request.remote_addr or ""
        if not _versuch_buchen(name, ip):
            fehler, code = "Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", 429
        else:
            nutzer = eine("SELECT * FROM nutzer WHERE anmeldename = ?", name)
            stimmt = passwort_stimmt(nutzer["passwort_hash"] if nutzer else LEERER_HASH,
                                     request.form.get("passwort", ""))
            if nutzer and stimmt and nutzer["aktiv"]:
                db().execute("DELETE FROM anmeldeversuche WHERE anmeldename = ? AND ip = ?",
                             (name, ip))
                antwort = redirect(url_for("tickets.liste"))
                _cookie_setzen(antwort, "sitzung", _sitzung_beginnen(nutzer["id"]),
                               int(SITZUNGSDAUER.total_seconds()))
                _cookie_setzen(antwort, "design", nutzer["design"], 365 * 86400)
                antwort.delete_cookie(_cookie("vorab"), path="/", httponly=True, samesite="Lax",
                                      secure=current_app.config["SICHERE_COOKIES"])
                return antwort
            fehler, code = "Anmeldename oder Passwort ist falsch.", 401
    neu = not g.csrf
    if neu:
        g.csrf = secrets.token_urlsafe(32)
    antwort = current_app.make_response(
        (render_template("anmelden.html", fehler=fehler, name=name), code))
    if neu:
        _cookie_setzen(antwort, "vorab", g.csrf)
    return antwort


@bp.post("/abmelden")
def abmelden():
    db().execute("DELETE FROM sitzungen WHERE token_hash = ?", (g.nutzer["token_hash"],))
    antwort = redirect(url_for("anmeldung.anmelden"))
    antwort.delete_cookie(_cookie("sitzung"), path="/", httponly=True, samesite="Lax",
                          secure=current_app.config["SICHERE_COOKIES"])
    return antwort


@bp.route("/passwort", methods=["GET", "POST"])
def passwort():
    fehler = ""
    if request.method == "POST":
        try:
            alt, neu = request.form.get("alt", ""), request.form.get("neu", "")
            # Gleiche Sperre wie bei der Anmeldung
            schluessel = (g.nutzer["anmeldename"], request.remote_addr or "")
            if not _versuch_buchen(*schluessel):
                raise Eingabefehler("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.")
            zeile = eine("SELECT passwort_hash FROM nutzer WHERE id = ?", g.nutzer["id"])
            if not passwort_stimmt(zeile["passwort_hash"], alt):
                raise Eingabefehler("Das bisherige Passwort ist falsch.")
            db().execute("DELETE FROM anmeldeversuche WHERE anmeldename = ? AND ip = ?", schluessel)
            neues_passwort(neu, g.nutzer["anmeldename"])
            if neu == alt:
                raise Eingabefehler("Das neue Passwort muss sich vom bisherigen unterscheiden.")
            if neu != request.form.get("neu2", ""):
                raise Eingabefehler("Die neuen Passwörter stimmen nicht überein.")
            neuer_hash = hasher.hash(neu)
            with transaktion() as con:
                con.execute("UPDATE nutzer SET passwort_hash = ?, passwort_aendern = 0 WHERE id = ?",
                            (neuer_hash, g.nutzer["id"]))
                # Alle anderen Geraete abmelden
                con.execute("DELETE FROM sitzungen WHERE nutzer_id = ? AND token_hash <> ?",
                            (g.nutzer["id"], g.nutzer["token_hash"]))
            melden("Das Passwort wurde geändert.")
            return redirect(url_for("tickets.liste"))
        except Eingabefehler as f:
            fehler = str(f)
    return render_template("passwort.html", fehler=fehler), 422 if fehler else 200


@bp.route("/design", methods=["GET", "POST"])
def design():
    if request.method == "POST":
        try:
            wert = auswahl(request.form, "design", "Design", DESIGNS)
        except Eingabefehler:
            abort(400)
        db().execute("UPDATE nutzer SET design = ? WHERE id = ?", (wert, g.nutzer["id"]))
        melden(f"Design gespeichert: {DESIGNS[wert]}")
        antwort = redirect(url_for("anmeldung.design"))
        _cookie_setzen(antwort, "design", wert, 365 * 86400)
        return antwort
    return render_template("design.html")
