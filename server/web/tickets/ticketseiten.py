"""Ticketliste, neues Ticket, Detailseite, Antworten und Bilder."""
from flask import (Blueprint, abort, g, redirect, render_template, request,
                   send_from_directory, url_for)

from . import bilder
from .anmeldung import ist_admin, melden
from .db import alle, db, eine, jetzt, transaktion
from .regeln import PRIORITAETEN, STATUS, Eingabefehler, auswahl, text, zeile

bp = Blueprint("tickets", __name__)
JE_SEITE = 50

ANSICHTEN = {
    "aktiv": ("Nicht erledigt", "t.status <> 'erledigt'"),
    "offen": ("offen", "t.status = 'offen'"),
    "arbeit": ("in Arbeit", "t.status = 'in Arbeit'"),
    "wartet": ("wartet auf Rückmeldung", "t.status = 'wartet auf Rückmeldung'"),
    "erledigt": ("erledigt", "t.status = 'erledigt'"),
    "alle": ("Alle", "1 = 1"),
}


def _rang(spalte, werte):
    return f"CASE {spalte} " + " ".join(f"WHEN '{w}' THEN {i}" for i, w in enumerate(werte)) + " END"


# Nur diese Ausdruecke gelangen in ORDER BY
SORTIERUNG = {
    "nummer": ("Nr.", "t.id"),
    "titel": ("Titel", "klein(t.titel)"),
    "status": ("Status", _rang("t.status", STATUS)),
    "prioritaet": ("Priorität", _rang("t.prioritaet", PRIORITAETEN)),
    "kategorie": ("Kategorie", "klein(k.name)"),
    "ersteller": ("Ersteller", "klein(n.anzeigename)"),
    "erstellt": ("Erstellt", "t.erstellt_am"),
    "geaendert": ("Letzte Änderung", "t.geaendert_am"),
}
ABSTEIGEND_ZUERST = {"nummer", "prioritaet", "erstellt", "geaendert"}

# Ungelesen: neues Ticket oder Beitrag bzw. Aenderung einer anderen Person seit dem letzten
# Aufruf. Interne Notizen zaehlen bewusst nicht. Der Platzhalter :ich ist die Nutzer-ID.
UNGELESEN = """(
    (g.gelesen_bis IS NULL AND t.ersteller_id <> :ich)
    OR EXISTS (SELECT 1 FROM kommentare x WHERE x.ticket_id = t.id AND x.autor_id <> :ich
               AND x.erstellt_am > coalesce(g.gelesen_bis, ''))
    OR EXISTS (SELECT 1 FROM aenderungen x WHERE x.ticket_id = t.id AND x.nutzer_id <> :ich
               AND x.erstellt_am > coalesce(g.gelesen_bis, '')))"""
TABELLEN = """FROM tickets t
    JOIN kategorien k ON k.id = t.kategorie_id
    JOIN nutzer n ON n.id = t.ersteller_id
    LEFT JOIN gelesen g ON g.ticket_id = t.id AND g.nutzer_id = :ich"""


def _sichtbar():
    """Einzige Stelle, die festlegt, welche Tickets jemand sehen darf."""
    return "1 = 1" if ist_admin() else "t.ersteller_id = :ich"


def zaehler():
    summen = ", ".join(f"coalesce(sum({bed}), 0) AS {name}" for name, (_, bed) in ANSICHTEN.items())
    return db().execute(
        f"SELECT {summen}, coalesce(sum({UNGELESEN}), 0) AS ungelesen {TABELLEN} WHERE {_sichtbar()}",
        {"ich": g.nutzer["id"]}).fetchone()


def ticket_holen(nr):
    ticket = db().execute(
        f"""SELECT t.*, k.name AS kategorie, n.anzeigename AS ersteller {TABELLEN}
            WHERE t.id = :nr AND {_sichtbar()}""", {"ich": g.nutzer["id"], "nr": nr}).fetchone()
    if ticket is None:
        abort(404)  # auch bei fremden Tickets: ihre Existenz bleibt verborgen
    return ticket


def kategorien_aktiv(zusaetzlich=None):
    return alle("SELECT id, name FROM kategorien WHERE aktiv = 1 OR id = ? ORDER BY reihenfolge, name",
                zusaetzlich)


def _kategorie(formular, erlaubt):
    return int(auswahl(formular, "kategorie", "Kategorie", {str(k["id"]) for k in erlaubt}))


@bp.get("/")
def start():
    return redirect(url_for("tickets.liste"))


@bp.get("/tickets")
def liste():
    a = request.args
    werte, bedingungen = {"ich": g.nutzer["id"]}, [_sichtbar()]
    filter_ = {}
    ansicht = "alle"
    if ist_admin():
        ansicht = a.get("ansicht") if a.get("ansicht") in ANSICHTEN else "aktiv"
        filter_["ansicht"] = ansicht
        bedingungen.append(ANSICHTEN[ansicht][1])
        suche = a.get("q", "").strip()[:100]
        if suche:
            filter_["q"] = suche
            werte["q"] = suche.casefold()
            werte["nr"] = suche.lstrip("#")
            bedingungen.append("""(instr(klein(t.titel), :q) OR instr(klein(t.beschreibung), :q)
                OR CAST(t.id AS TEXT) = :nr OR instr(klein(n.anzeigename), :q)
                OR EXISTS (SELECT 1 FROM kommentare c WHERE c.ticket_id = t.id
                           AND instr(klein(c.text), :q)))""")
        if a.get("prioritaet") in PRIORITAETEN:
            filter_["prioritaet"] = werte["prio"] = a["prioritaet"]
            bedingungen.append("t.prioritaet = :prio")
        for feld, spalte in (("kategorie", "t.kategorie_id"), ("ersteller", "t.ersteller_id")):
            wert = a.get(feld, type=int)
            if wert is not None and 0 < wert < 2**31:
                filter_[feld] = werte[feld] = wert
                bedingungen.append(f"{spalte} = :{feld}")
    sort = a.get("sort") if a.get("sort") in SORTIERUNG else "geaendert"
    richtung = a.get("richtung")
    if richtung not in ("auf", "ab"):
        richtung = "ab" if sort in ABSTEIGEND_ZUERST else "auf"

    wo = " AND ".join(bedingungen)
    anzahl = db().execute(f"SELECT count(*) {TABELLEN} WHERE {wo}", werte).fetchone()[0]
    seiten = max(1, -(-anzahl // JE_SEITE))
    seite = min(max(1, a.get("seite", 1, type=int)), seiten)
    tickets = db().execute(
        f"""SELECT t.*, k.name AS kategorie, n.anzeigename AS ersteller, {UNGELESEN} AS neu
            {TABELLEN} WHERE {wo}
            ORDER BY {SORTIERUNG[sort][1]} {'DESC' if richtung == 'ab' else 'ASC'}, t.id DESC
            LIMIT {JE_SEITE} OFFSET {(seite - 1) * JE_SEITE}""", werte).fetchall()
    return render_template(
        "liste.html", tickets=tickets, anzahl=anzahl, seite=seite, seiten=seiten, filter=filter_,
        ansicht=ansicht, ansicht_name=ANSICHTEN[ansicht][0] if ist_admin() else "Meine Tickets",
        sort=sort, richtung=richtung, SORTIERUNG=SORTIERUNG, ABSTEIGEND_ZUERST=ABSTEIGEND_ZUERST,
        kategorien=alle("SELECT id, name FROM kategorien ORDER BY reihenfolge, name") if ist_admin() else [],
        nutzer=alle("SELECT id, anzeigename FROM nutzer ORDER BY klein(anzeigename)") if ist_admin() else [])


def _anhaenge_eintragen(con, ticket_id, kommentar_id, neue, zeit):
    con.executemany(
        """INSERT INTO anhaenge (ticket_id, kommentar_id, dateiname, speichername, typ, groesse, erstellt_am)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [(ticket_id, kommentar_id, b["dateiname"], b["speichername"], b["typ"], b["groesse"], zeit)
         for b in neue])


@bp.route("/tickets/neu", methods=["GET", "POST"])
def neu():
    fehler, kategorien = "", kategorien_aktiv()
    if request.method == "POST":
        f = request.form
        neue = []
        try:
            titel = zeile(f, "titel", "Titel", 120)
            beschreibung = text(f, "beschreibung", "Beschreibung", 5000)
            kategorie = _kategorie(f, kategorien)
            prioritaet = auswahl(f, "prioritaet", "Priorität", PRIORITAETEN)
            neue = bilder.annehmen(request.files.getlist("bilder"))
            zeit = jetzt()
            try:
                with transaktion() as con:
                    nr = con.execute(
                        """INSERT INTO tickets (titel, beschreibung, kategorie_id, prioritaet,
                               ersteller_id, erstellt_am, geaendert_am) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (titel, beschreibung, kategorie, prioritaet, g.nutzer["id"], zeit, zeit)).lastrowid
                    _anhaenge_eintragen(con, nr, None, neue, zeit)
            except BaseException:
                bilder.verwerfen(neue)
                raise
            melden(f"Ticket {nr} wurde erstellt.")
            return redirect(url_for("tickets.detail", nr=nr))
        except Eingabefehler as e:
            fehler = str(e)
    return render_template("neu.html", fehler=fehler, kategorien=kategorien, f=request.form,
                           hatte_bilder=any(d.filename for d in request.files.getlist("bilder"))
                           ), 422 if fehler else 200


def _detail_anzeigen(nr, fehler="", bereich=""):
    ticket = ticket_holen(nr)
    ich = g.nutzer["id"]
    # Zeitpunkt vor dem Lesen: was danach eintrifft, bleibt ungelesen
    db().execute("""INSERT INTO gelesen (nutzer_id, ticket_id, gelesen_bis) VALUES (?, ?, ?)
                    ON CONFLICT DO UPDATE SET gelesen_bis = excluded.gelesen_bis""", (ich, nr, jetzt()))
    verlauf = [dict(z, art="kommentar") for z in alle(
        """SELECT x.id, x.text, x.erstellt_am, n.anzeigename AS name FROM kommentare x
           JOIN nutzer n ON n.id = x.autor_id WHERE x.ticket_id = ?""", nr)]
    verlauf += [dict(z, art="aenderung") for z in alle(
        """SELECT x.id, x.feld, x.alt, x.neu, x.erstellt_am, n.anzeigename AS name FROM aenderungen x
           JOIN nutzer n ON n.id = x.nutzer_id WHERE x.ticket_id = ?""", nr)]
    verlauf.sort(key=lambda z: z["erstellt_am"])
    anhaenge = {}
    for z in alle("SELECT * FROM anhaenge WHERE ticket_id = ? ORDER BY id", nr):
        anhaenge.setdefault(z["kommentar_id"], []).append(z)
    notizen = alle("""SELECT x.text, x.erstellt_am, n.anzeigename AS name FROM interne_notizen x
                      JOIN nutzer n ON n.id = x.autor_id WHERE x.ticket_id = ? ORDER BY x.id""",
                   nr) if ist_admin() else []
    return render_template(
        "detail.html", t=ticket, verlauf=verlauf, anhaenge=anhaenge, notizen=notizen,
        fehler=fehler, bereich=bereich, f=request.form,
        kategorien=kategorien_aktiv(ticket["kategorie_id"]) if ist_admin() else [],
        darf_antworten=ist_admin() or not ticket["bestaetigt_am"],
        ist_ersteller=ticket["ersteller_id"] == ich), 422 if fehler else 200


@bp.get("/tickets/<int:nr>")
def detail(nr):
    return _detail_anzeigen(nr)


def aenderung_buchen(con, ticket, neu, zeit):
    """Schreibt geaenderte Felder ins Ticket und in den Verlauf. neu: {feld: wert}"""
    for feld, wert in neu.items():
        assert feld in ("titel", "status", "prioritaet", "kategorie_id")
        if wert == ticket[feld]:
            continue
        alt_text, neu_text = ticket[feld], wert
        if feld == "kategorie_id":
            alt_text = ticket["kategorie"]
            neu_text = con.execute("SELECT name FROM kategorien WHERE id = ?", (wert,)).fetchone()["name"]
        con.execute(f"UPDATE tickets SET {feld} = ?, geaendert_am = ? WHERE id = ?",
                    (wert, zeit, ticket["id"]))
        if feld == "status":
            con.execute("UPDATE tickets SET bestaetigt_am = NULL WHERE id = ?", (ticket["id"],))
        name = {"titel": "Titel", "status": "Status", "prioritaet": "Priorität",
                "kategorie_id": "Kategorie"}[feld]
        con.execute("""INSERT INTO aenderungen (ticket_id, nutzer_id, feld, alt, neu, erstellt_am)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (ticket["id"], g.nutzer["id"], name, alt_text, neu_text, zeit))


@bp.post("/tickets/<int:nr>/antwort")
def antwort(nr):
    ticket_holen(nr)
    neue = []
    try:
        inhalt = text(request.form, "text", "Nachricht", 5000)
        status = None
        if ist_admin() and request.form.get("status"):
            status = auswahl(request.form, "status", "Status danach", STATUS)
        neue = bilder.annehmen(request.files.getlist("bilder"))
        try:
            with transaktion() as con:
                ticket = ticket_holen(nr)  # in der Transaktion erneut lesen
                if not ist_admin():
                    if ticket["bestaetigt_am"]:
                        raise Eingabefehler("Das Ticket ist abgeschlossen. Bitte ein neues Ticket erstellen.")
                    if ticket["status"] == "wartet auf Rückmeldung":
                        status = "in Arbeit"
                zeit = jetzt()
                kommentar = con.execute(
                    "INSERT INTO kommentare (ticket_id, autor_id, text, erstellt_am) VALUES (?, ?, ?, ?)",
                    (nr, g.nutzer["id"], inhalt, zeit)).lastrowid
                _anhaenge_eintragen(con, nr, kommentar, neue, zeit)
                con.execute("UPDATE tickets SET geaendert_am = ? WHERE id = ?", (zeit, nr))
                if status:
                    aenderung_buchen(con, ticket, {"status": status}, zeit)
        except BaseException:
            bilder.verwerfen(neue)
            raise
    except Eingabefehler as e:
        return _detail_anzeigen(nr, str(e), "antwort")
    melden("Die Antwort wurde gesendet.")
    return redirect(url_for("tickets.detail", nr=nr))


@bp.post("/tickets/<int:nr>/abschluss")
def abschluss(nr):
    """Ersteller bestaetigt die Erledigung oder meldet, dass das Problem weiter besteht."""
    aktion = request.form.get("aktion")
    if aktion not in ("erledigt", "besteht"):
        abort(400)
    with transaktion() as con:
        ticket = ticket_holen(nr)
        if ticket["ersteller_id"] != g.nutzer["id"]:
            abort(403)
        zeit = jetzt()
        if ticket["bestaetigt_am"]:
            meldung = "Das Ticket ist bereits abgeschlossen."
        elif aktion == "erledigt":
            aenderung_buchen(con, ticket, {"status": "erledigt"}, zeit)
            con.execute("UPDATE tickets SET bestaetigt_am = ?, geaendert_am = ? WHERE id = ?",
                        (zeit, zeit, nr))
            con.execute("""INSERT INTO aenderungen (ticket_id, nutzer_id, feld, alt, neu, erstellt_am)
                           VALUES (?, ?, 'Bestätigung', '', 'als erledigt bestätigt', ?)""",
                        (nr, g.nutzer["id"], zeit))
            meldung = "Das Ticket ist abgeschlossen."
        elif ticket["status"] == "erledigt":
            aenderung_buchen(con, ticket, {"status": "offen"}, zeit)
            meldung = "Das Ticket ist wieder offen."
        else:
            meldung = "Das Ticket ist noch in Bearbeitung."
    melden(meldung)
    return redirect(url_for("tickets.detail", nr=nr))


@bp.post("/tickets/<int:nr>/angaben")
def angaben(nr):
    if not ist_admin():
        abort(403)
    ticket = ticket_holen(nr)
    f = request.form
    try:
        neu_ = {
            "titel": zeile(f, "titel", "Titel", 120),
            "status": auswahl(f, "status", "Status", STATUS),
            "prioritaet": auswahl(f, "prioritaet", "Priorität", PRIORITAETEN),
            "kategorie_id": _kategorie(f, kategorien_aktiv(ticket["kategorie_id"])),
        }
    except Eingabefehler as e:
        return _detail_anzeigen(nr, str(e), "angaben")
    # Nur Felder uebernehmen, die im Formular wirklich geaendert wurden. Sonst wuerde eine
    # laenger offene Seite z. B. eine zwischenzeitliche Bestaetigung ueberschreiben.
    neu_ = {k: v for k, v in neu_.items() if str(v) != f.get("alt_" + k, "")}
    with transaktion() as con:
        aenderung_buchen(con, ticket_holen(nr), neu_, jetzt())
    melden("Die Angaben wurden gespeichert." if neu_ else "Es wurde nichts geändert.")
    return redirect(url_for("tickets.detail", nr=nr))


@bp.post("/tickets/<int:nr>/notiz")
def notiz(nr):
    if not ist_admin():
        abort(403)
    ticket_holen(nr)
    try:
        inhalt = text(request.form, "notiz", "Notiz", 5000)
    except Eingabefehler as e:
        return _detail_anzeigen(nr, str(e), "notiz")
    # Kein Eintrag in geaendert_am: Nutzer sollen von Notizen nichts bemerken
    db().execute("INSERT INTO interne_notizen (ticket_id, autor_id, text, erstellt_am) VALUES (?, ?, ?, ?)",
                 (nr, g.nutzer["id"], inhalt, jetzt()))
    melden("Die Notiz wurde gespeichert.")
    return redirect(url_for("tickets.detail", nr=nr))


@bp.get("/anhaenge/<int:nr>")
def anhang(nr):
    datei = eine("SELECT * FROM anhaenge WHERE id = ?", nr)
    if datei is None:
        abort(404)
    ticket_holen(datei["ticket_id"])
    antwort_ = send_from_directory(bilder.ordner().absolute(), datei["speichername"],
                                   mimetype=datei["typ"], download_name=datei["dateiname"], max_age=0)
    antwort_.headers["Cache-Control"] = "private, no-cache"
    antwort_.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return antwort_
