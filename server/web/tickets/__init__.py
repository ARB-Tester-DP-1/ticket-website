"""IT-Tickets: kleines Ticketsystem fuer das Heimnetz."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Flask, g, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from . import admin, anmeldung, befehle, db, ticketseiten
from .regeln import DESIGNS, MAX_BILDER, MAX_BILD_BYTES, PRIORITAETEN, STATUS

FEHLER = {
    400: "Die Anfrage war ungültig. Bitte die Seite neu laden und erneut versuchen.",
    403: "Dafür fehlt die Berechtigung.",
    404: "Nicht gefunden.",
    405: "Diese Aktion ist hier nicht möglich.",
    413: "Die Bilder sind zusammen zu groß. Erlaubt sind 5 Bilder mit je 5 MB.",
    500: "Es ist ein Fehler aufgetreten. Bitte später erneut versuchen.",
}


def create_app(einstellungen=None):
    app = Flask(__name__)
    app.config.update(
        DATEN=os.environ.get("TICKETS_DATEN", os.path.abspath("daten")),
        ZEITZONE=os.environ.get("TICKETS_ZEITZONE", "Europe/Berlin"),
        # Nur fuer die Entwicklung ohne HTTPS auf 0 setzen
        SICHERE_COOKIES=os.environ.get("TICKETS_SICHERE_COOKIES", "1") != "0",
        MAX_CONTENT_LENGTH=MAX_BILDER * MAX_BILD_BYTES + 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=200_000,
        MAX_FORM_PARTS=100,
    )
    app.config.update(einstellungen or {})
    # Genau ein vorgeschalteter Proxy (Caddy)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    # flask wiederherstellen ersetzt die Datenbank. Eine beschaedigte darf dabei nicht stoeren.
    if sys.argv[1:2] != ["wiederherstellen"]:
        db.einrichten(app)
    app.teardown_appcontext(db.schliessen)
    app.before_request(anmeldung.pruefen)
    app.register_blueprint(anmeldung.bp)
    app.register_blueprint(ticketseiten.bp)
    app.register_blueprint(admin.bp)
    befehle.registrieren(app)

    zone = ZoneInfo(app.config["ZEITZONE"])

    def ortszeit(wert, form):
        return datetime.fromisoformat(wert).astimezone(zone).strftime(form)

    app.add_template_filter(lambda w: ortszeit(w, "%d.%m.%Y %H:%M"), "zeit")
    app.add_template_filter(lambda w: ortszeit(w, "%d.%m.%Y"), "datum")

    @app.template_filter("groesse")
    def groesse(byte):
        if byte < 1024 * 1024:
            return f"{max(1, round(byte / 1024))} KB"
        return f"{byte / 1024 / 1024:.1f} MB".replace(".", ",")

    @app.context_processor
    def vorgaben():
        nutzer = g.get("nutzer")
        werte = {
            "ich": nutzer,
            "csrf": g.get("csrf", ""),
            "meldung": anmeldung.meldung_abholen() if nutzer else "",
            "design": anmeldung.aktuelles_design(),
            "DESIGNS": DESIGNS,
            "STATUS": STATUS,
            "PRIORITAETEN": PRIORITAETEN,
        }
        if nutzer and not anmeldung.eingeschraenkt():
            werte["zaehler"] = ticketseiten.zaehler()
        return werte

    @app.get("/gesund")
    def gesund():
        db.eine("SELECT 1")
        return "ok\n", 200, {"Content-Type": "text/plain"}

    for code, text in FEHLER.items():
        app.register_error_handler(
            code, lambda _f, c=code, t=text: (render_template("fehler.html", text=t), c)
        )

    # Zu grosse Nummern in der Adresse
    app.register_error_handler(
        OverflowError, lambda _f: (render_template("fehler.html", text=FEHLER[404]), 404))

    @app.after_request
    def kopfzeilen(antwort):
        antwort.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        antwort.headers["X-Content-Type-Options"] = "nosniff"
        antwort.headers["Referrer-Policy"] = "same-origin"
        antwort.headers["X-Robots-Tag"] = "noindex, nofollow"
        if antwort.mimetype == "text/html":
            antwort.headers["Cache-Control"] = "no-store"
        return antwort

    return app
