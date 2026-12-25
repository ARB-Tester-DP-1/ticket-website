"""Anmeldung, Sitzungen, CSRF-Schutz, Passwort, Zwei-Faktor und Design."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import (Blueprint, abort, current_app, g, redirect, render_template,
                   request, url_for)

from . import zweifaktor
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
# Ueber alle IP-Adressen, gegen verteilte Angriffe. Gilt nicht fuer Browser, die sich schon
# einmal angemeldet haben: So kann niemand einen Nutzer von seinem eigenen Geraet aussperren.
VERSUCHE_GESAMT = 30
FENSTER_GESAMT = timedelta(hours=24)
# Ohne Dauer: je nach Grenze sind es bis zu 15 Minuten oder bis zu 24 Stunden
ZU_VIELE_VERSUCHE = "Zu viele Fehlversuche. Bitte später erneut versuchen. Hilft das nicht, den Admin fragen."
FRIST_CODE = timedelta(minutes=10)
GERAETEDAUER = timedelta(days=365)

# Alles, was hier nicht steht, verlangt eine Anmeldung
OFFEN = {"anmeldung.anmelden", "anmeldung.code", "static", "gesund"}
VOR_PASSWORTWECHSEL = OFFEN | {"anmeldung.passwort", "anmeldung.abmelden"}
VOR_ZWEI_FAKTOR = VOR_PASSWORTWECHSEL | {"anmeldung.zwei_faktor"}


def _cookie(name):
    # __Host-: nur ueber HTTPS, nur dieser Host
    return f"__Host-{name}" if current_app.config["SICHERE_COOKIES"] else name


def _cookie_setzen(antwort, name, wert, dauer=None):
    antwort.set_cookie(
        _cookie(name), wert, max_age=dauer, path="/", httponly=True, samesite="Lax",
        secure=current_app.config["SICHERE_COOKIES"],
    )


def _cookie_loeschen(antwort, name):
    antwort.delete_cookie(_cookie(name), path="/", httponly=True, samesite="Lax",
                          secure=current_app.config["SICHERE_COOKIES"])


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
                      n.passwort_aendern, n.design,
                      EXISTS (SELECT 1 FROM zwei_faktor z WHERE z.nutzer_id = n.id AND z.aktiv = 1) AS zwei_faktor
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
        # Ohne Anmeldung gibt es nur kleine Formulare
        request.max_content_length = 16 * 1024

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
    if zwei_faktor_fehlt() and request.endpoint not in VOR_ZWEI_FAKTOR:
        return redirect(url_for("anmeldung.zwei_faktor"))
    return None


def zwei_faktor_fehlt():
    """Fuer Admins ist der zweite Faktor Pflicht."""
    return ist_admin() and not g.nutzer["zwei_faktor"]


def eingeschraenkt():
    return bool(g.nutzer["passwort_aendern"]) or zwei_faktor_fehlt()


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


class PasswortGeaendert(Exception):
    """Waehrend der Anmeldung kam ein neues Passwort dazwischen."""


def _noch_gueltig(con, nutzer):
    """In der Transaktion, die den Zugang anlegt: Gilt noch das Passwort, das geprueft wurde?
    Sonst ueberlebt eine laufende Anmeldung das neue Startpasswort."""
    if not con.execute("SELECT 1 FROM nutzer WHERE id = ? AND passwort_hash = ? AND aktiv = 1",
                       (nutzer["id"], nutzer["passwort_hash"])).fetchone():
        raise PasswortGeaendert


def _sitzung_beginnen(nutzer):
    token = secrets.token_urlsafe(32)
    with transaktion() as con:
        _noch_gueltig(con, nutzer)
        con.execute("DELETE FROM sitzungen WHERE laeuft_ab_am <= ?", (jetzt(),))
        con.execute(
            """INSERT INTO sitzungen (token_hash, nutzer_id, csrf_token, erstellt_am, laeuft_ab_am)
               VALUES (?, ?, ?, ?, ?)""",
            (_hash(token), nutzer["id"], secrets.token_urlsafe(32), jetzt(), jetzt(SITZUNGSDAUER)),
        )
    return token


def _bekanntes_geraet(name):
    token = request.cookies.get(_cookie("geraet"), "")
    return bool(token) and eine(
        """SELECT 1 FROM geraete d JOIN nutzer n ON n.id = d.nutzer_id
           WHERE d.token_hash = ? AND n.anmeldename = ? AND d.gesehen_am > ?""",
        _hash(token), name, jetzt(-GERAETEDAUER)) is not None


def _versuch_buchen(name, ip):
    """Bucht den Versuch vor der Pruefung, damit parallele Anfragen mitzaehlen.
    Liefert False, wenn gesperrt ist."""
    bekannt = g.nutzer is not None or _bekanntes_geraet(name)
    with transaktion() as con:
        con.execute("DELETE FROM anmeldeversuche WHERE zeitpunkt <= ?", (jetzt(-FENSTER_GESAMT),))
        zeile = con.execute(
            """SELECT count(*) AS je_ip, coalesce(sum(anmeldename = ?), 0) AS je_konto
               FROM anmeldeversuche WHERE ip = ? AND zeitpunkt > ?""",
            (name, ip, jetzt(-SPERRDAUER))).fetchone()
        if zeile["je_konto"] >= VERSUCHE_JE_KONTO or zeile["je_ip"] >= VERSUCHE_JE_IP:
            return False
        gesamt = con.execute("SELECT count(*) FROM anmeldeversuche WHERE anmeldename = ?", (name,)).fetchone()[0]
        if gesamt >= VERSUCHE_GESAMT and not bekannt:
            return False
        con.execute("INSERT INTO anmeldeversuche (anmeldename, ip, zeitpunkt) VALUES (?, ?, ?)",
                    (name, ip, jetzt()))
    return True


def passwort_stimmt(gespeichert, eingabe):
    try:
        return hasher.verify(gespeichert, eingabe[:MAX_PASSWORT + 1])
    except (VerificationError, InvalidHashError):
        return False


def _einlassen(nutzer):
    """Beginnt die Sitzung, nachdem alle Faktoren geprueft sind."""
    antwort = redirect(url_for("tickets.liste"))
    _cookie_setzen(antwort, "sitzung", _sitzung_beginnen(nutzer), int(SITZUNGSDAUER.total_seconds()))
    _cookie_setzen(antwort, "design", nutzer["design"], 365 * 86400)
    geraet = request.cookies.get(_cookie("geraet"), "")
    # Nur selbst vergebene Werte weiterverwenden
    if not geraet or not eine("SELECT 1 FROM geraete WHERE token_hash = ?", _hash(geraet)):
        geraet = secrets.token_urlsafe(32)
    with transaktion() as con:
        con.execute("DELETE FROM geraete WHERE gesehen_am <= ?", (jetzt(-GERAETEDAUER),))
        con.execute("INSERT OR REPLACE INTO geraete (token_hash, nutzer_id, gesehen_am) VALUES (?, ?, ?)",
                    (_hash(geraet), nutzer["id"], jetzt()))
    _cookie_setzen(antwort, "geraet", geraet, int(GERAETEDAUER.total_seconds()))
    _cookie_loeschen(antwort, "vorab")
    _cookie_loeschen(antwort, "zwischen")
    return antwort


@bp.route("/anmelden", methods=["GET", "POST"])
def anmelden():
    if g.nutzer:
        return redirect(url_for("tickets.liste"))
    fehler, code, name = "", 200, ""
    if request.method == "POST":
        name = request.form.get("anmeldename", "").strip().lower()[:100]
        ip = request.remote_addr or ""
        if not _versuch_buchen(name, ip):
            fehler, code = ZU_VIELE_VERSUCHE, 429
        else:
            nutzer = eine("SELECT * FROM nutzer WHERE anmeldename = ?", name)
            stimmt = passwort_stimmt(nutzer["passwort_hash"] if nutzer else LEERER_HASH,
                                     request.form.get("passwort", ""))
            if nutzer and stimmt and nutzer["aktiv"]:
                db().execute("DELETE FROM anmeldeversuche WHERE anmeldename = ? AND ip = ?",
                             (name, ip))
                try:
                    if not eine("SELECT 1 FROM zwei_faktor WHERE nutzer_id = ? AND aktiv = 1", nutzer["id"]):
                        return _einlassen(nutzer)
                    token = secrets.token_urlsafe(32)
                    with transaktion() as con:
                        _noch_gueltig(con, nutzer)
                        con.execute("DELETE FROM anmeldung_offen WHERE laeuft_ab_am <= ?", (jetzt(),))
                        con.execute(
                            "INSERT INTO anmeldung_offen (token_hash, nutzer_id, laeuft_ab_am) VALUES (?, ?, ?)",
                            (_hash(token), nutzer["id"], jetzt(FRIST_CODE)))
                    antwort = redirect(url_for("anmeldung.code"))
                    _cookie_setzen(antwort, "zwischen", token, int(FRIST_CODE.total_seconds()))
                    return antwort
                except PasswortGeaendert:
                    pass  # wie ein falsches Passwort
            fehler, code = "Anmeldename oder Passwort ist falsch.", 401
    neu = not g.csrf
    if neu:
        g.csrf = secrets.token_urlsafe(32)
    antwort = current_app.make_response(
        (render_template("anmelden.html", fehler=fehler, name=name), code))
    if neu:
        _cookie_setzen(antwort, "vorab", g.csrf)
    return antwort


@bp.route("/anmelden/code", methods=["GET", "POST"])
def code():
    """Zweiter Schritt der Anmeldung."""
    schluessel = _hash(request.cookies.get(_cookie("zwischen"), ""))
    nutzer = None if g.nutzer else eine(
        """SELECT n.* FROM anmeldung_offen o JOIN nutzer n ON n.id = o.nutzer_id
           WHERE o.token_hash = ? AND o.laeuft_ab_am > ? AND n.aktiv = 1""", schluessel, jetzt())
    if nutzer is None:
        return redirect(url_for("anmeldung.anmelden"))
    fehler = ""
    if request.method == "POST":
        try:
            zweifaktor.pruefen(nutzer["id"], request.form.get("code", ""))
            db().execute("DELETE FROM anmeldung_offen WHERE token_hash = ?", (schluessel,))
            return _einlassen(nutzer)
        except PasswortGeaendert:
            return redirect(url_for("anmeldung.anmelden"))
        except Eingabefehler as f:
            fehler = str(f)
    return render_template("code.html", fehler=fehler), 401 if fehler else 200


@bp.route("/zwei-faktor", methods=["GET", "POST"])
def zwei_faktor():
    """Einrichten oder wieder entfernen, beides nur mit Passwort und Code."""
    ich, fehler = g.nutzer, ""
    if request.method == "POST":
        try:
            versuch = (ich["anmeldename"], request.remote_addr or "")
            if not _versuch_buchen(*versuch):
                raise Eingabefehler(ZU_VIELE_VERSUCHE)
            zeile = eine("SELECT passwort_hash FROM nutzer WHERE id = ?", ich["id"])
            if not passwort_stimmt(zeile["passwort_hash"], request.form.get("passwort", "")):
                raise Eingabefehler("Das Passwort ist falsch.")
            db().execute("DELETE FROM anmeldeversuche WHERE anmeldename = ? AND ip = ?", versuch)
            if not ich["zwei_faktor"]:
                codes = zweifaktor.einschalten(ich["id"], request.form.get("code", ""), ich["token_hash"])
                return render_template("ersatzcodes.html", codes=codes)
            zweifaktor.pruefen(ich["id"], request.form.get("code", ""))
            with transaktion() as con:
                zweifaktor.entfernen(con, ich["id"])
            melden("Die Zwei-Faktor-Anmeldung wurde entfernt.")
            return redirect(url_for("anmeldung.zwei_faktor"))
        except Eingabefehler as f:
            fehler = str(f)
    geheimnis = None if ich["zwei_faktor"] else zweifaktor.vorbereiten(ich["id"])
    return render_template(
        "zwei_faktor.html", fehler=fehler, geheimnis=geheimnis,
        qr=zweifaktor.qrcode(geheimnis, ich["anmeldename"]) if geheimnis else "",
        uebrig=eine("SELECT count(*) FROM ersatzcodes WHERE nutzer_id = ?", ich["id"])[0],
    ), 422 if fehler else 200


@bp.post("/abmelden")
def abmelden():
    db().execute("DELETE FROM sitzungen WHERE token_hash = ?", (g.nutzer["token_hash"],))
    antwort = redirect(url_for("anmeldung.anmelden"))
    _cookie_loeschen(antwort, "sitzung")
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
                raise Eingabefehler(ZU_VIELE_VERSUCHE)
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
                # Setzt der Admin im selben Augenblick ein Startpasswort, gilt seines
                if con.execute("""UPDATE nutzer SET passwort_hash = ?, passwort_aendern = 0
                                  WHERE id = ? AND passwort_hash = ?""",
                               (neuer_hash, g.nutzer["id"], zeile["passwort_hash"])).rowcount == 0:
                    raise Eingabefehler("Das Passwort wurde inzwischen geändert. Bitte neu anmelden.")
                # Alle anderen Geraete abmelden
                con.execute("DELETE FROM sitzungen WHERE nutzer_id = ? AND token_hash <> ?",
                            (g.nutzer["id"], g.nutzer["token_hash"]))
                con.execute("DELETE FROM anmeldung_offen WHERE nutzer_id = ?", (g.nutzer["id"],))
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
