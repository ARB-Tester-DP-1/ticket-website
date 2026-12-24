import re
import time

import pytest

from tickets import create_app, zweifaktor
from tickets.anmeldung import hasher
from tickets.db import db, jetzt

PASSWORT = "Richtig-Pferd-42"
HASH = hasher.hash(PASSWORT)


GEHEIMNIS = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


def code(versatz=0, geheimnis=GEHEIMNIS):
    return zweifaktor.einmalcode(geheimnis, int(time.time()) // 30 + versatz)


class Browser:
    """Testclient, der CSRF-Token wie ein Browser aus dem Formular uebernimmt."""

    def __init__(self, app, ip="192.168.178.20"):
        self.client = app.test_client()
        self.kopf = {"X-Forwarded-For": ip}

    def get(self, pfad, **kw):
        return self.client.get(pfad, headers=self.kopf, **kw)

    def token(self, pfad="/design"):
        treffer = re.search(r'name="csrf" value="([^"]+)"', self.get(pfad).text)
        return treffer.group(1) if treffer else ""

    def post(self, pfad, daten=None, csrf=None, kopf=None, **kw):
        daten = dict(daten or {}, csrf=self.token() if csrf is None else csrf)
        return self.client.post(pfad, data=daten, headers={**self.kopf, **(kopf or {})}, **kw)

    def anmelden(self, name, passwort=PASSWORT):
        return self.post("/anmelden", {"anmeldename": name, "passwort": passwort},
                         csrf=self.token("/anmelden"))


@pytest.fixture
def app(tmp_path):
    app = create_app({"DATEN": str(tmp_path / "daten"), "SICHERE_COOKIES": False, "TESTING": True})
    with app.app_context():
        for nr, (name, rolle) in enumerate((("chef", "admin"), ("anna", "nutzer"), ("bernd", "nutzer")), 1):
            db().execute("""INSERT INTO nutzer (id, anmeldename, anzeigename, passwort_hash, rolle,
                            passwort_aendern, erstellt_am) VALUES (?, ?, ?, ?, ?, 0, ?)""",
                         (nr, name, name.title(), HASH, rolle, jetzt()))
        db().execute("INSERT INTO zwei_faktor (nutzer_id, geheimnis, aktiv) VALUES (1, ?, 1)", (GEHEIMNIS,))
    return app


@pytest.fixture
def sql(app):
    def ausfuehren(anweisung, *werte):
        with app.app_context():
            return [tuple(z) for z in db().execute(anweisung, werte).fetchall()]
    return ausfuehren


def _angemeldet(app, name):
    b = Browser(app)
    antwort = b.anmelden(name)
    if name == "chef":
        assert antwort.headers["Location"] == "/anmelden/code"
        with app.app_context():  # Tests melden sich mehrfach im selben Zeitfenster an
            db().execute("UPDATE zwei_faktor SET letzter_schritt = 0")
        antwort = b.post("/anmelden/code", {"code": code()}, csrf=b.token("/anmelden/code"))
    assert antwort.headers["Location"] == "/tickets"
    return b


@pytest.fixture
def chef(app):
    return _angemeldet(app, "chef")


@pytest.fixture
def anna(app):
    return _angemeldet(app, "anna")


@pytest.fixture
def bernd(app):
    return _angemeldet(app, "bernd")


@pytest.fixture
def gast(app):
    return Browser(app)


TICKET = {"titel": "WLAN langsam", "beschreibung": "Im Gästezimmer", "kategorie": "1", "prioritaet": "hoch"}


@pytest.fixture
def ticket(anna):
    antwort = anna.post("/tickets/neu", TICKET)
    assert antwort.status_code == 302, antwort.text
    return int(antwort.headers["Location"].rsplit("/", 1)[1])
