import io
import re

import pytest
from PIL import Image

from tickets import anmeldung

from .conftest import PASSWORT, TICKET, Browser


# --- Anmeldung ---------------------------------------------------------------

def test_sperre_nach_fuenf_fehlversuchen(app, gast):
    for _ in range(5):
        assert gast.anmelden("anna", "falsch").status_code == 401
    assert gast.anmelden("anna", PASSWORT).status_code == 429
    # Von einem anderen Geraet aus bleibt das Konto nutzbar
    assert Browser(app, ip="192.168.178.99").anmelden("anna").status_code == 302


def test_sperre_endet_nach_15_minuten(gast, sql):
    for _ in range(5):
        gast.anmelden("anna", "falsch")
    sql("UPDATE anmeldeversuche SET zeitpunkt = ?", anmeldung.jetzt(-anmeldung.SPERRDAUER))
    assert gast.anmelden("anna").status_code == 302


def test_meldung_nennt_keine_falsche_dauer(app, gast, sql):
    """Nach 30 Versuchen gilt die Sperre bis zu 24 Stunden, nicht 15 Minuten."""
    for _ in range(anmeldung.VERSUCHE_GESAMT // anmeldung.VERSUCHE_JE_KONTO):
        for _ in range(anmeldung.VERSUCHE_JE_KONTO):
            assert gast.anmelden("anna", "falsch").status_code == 401
        sql("UPDATE anmeldeversuche SET zeitpunkt = ?", anmeldung.jetzt(-anmeldung.SPERRDAUER))
    antwort = Browser(app, ip="192.168.178.99").anmelden("anna")
    assert antwort.status_code == 429
    assert "Zu viele Fehlversuche" in antwort.text and "15 Minuten" not in antwort.text


def test_sperre_je_ip_ueber_viele_namen(gast):
    for i in range(20):
        assert gast.anmelden(f"name{i}", "falsch").status_code == 401
    assert gast.anmelden("anna").status_code == 429


def test_sperre_gilt_auch_beim_passwortwechsel(anna):
    daten = {"alt": "falsch", "neu": "Ganz-neues-77", "neu2": "Ganz-neues-77"}
    for _ in range(5):
        assert "bisherige Passwort ist falsch" in anna.post("/passwort", daten).text
    assert "Zu viele Fehlversuche" in anna.post("/passwort", daten | {"alt": PASSWORT}).text


def test_gleiche_meldung_fuer_unbekannte_namen(gast):
    texte = [re.sub(r'value="[^"]*"', "", gast.anmelden(n, "falsch").text) for n in ("anna", "gibtsnicht")]
    assert texte[0] == texte[1]


def test_passwoerter_und_sitzungen_nur_als_hash(anna, sql):
    assert all(h.startswith("$argon2id$") for h, in sql("SELECT passwort_hash FROM nutzer"))
    token = anna.client.get_cookie("sitzung").value
    assert sql("SELECT count(*) FROM sitzungen WHERE token_hash = ?", token) == [(0,)]


def test_cookies_sind_geschuetzt(app):
    app.config["SICHERE_COOKIES"] = True
    b = app.test_client()
    seite = b.get("/anmelden", base_url="https://pi:8443")
    csrf = re.search(r'name="csrf" value="([^"]+)"', seite.text).group(1)
    antwort = b.post("/anmelden", base_url="https://pi:8443",
                     data={"anmeldename": "anna", "passwort": PASSWORT, "csrf": csrf})
    cookie = next(c for c in antwort.headers.getlist("Set-Cookie") if "sitzung" in c)
    assert cookie.startswith("__Host-sitzung=")
    assert all(teil in cookie for teil in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/"))


def test_startpasswort_muss_geaendert_werden(app, chef):
    seite = chef.post("/admin/nutzer/neu", {"anzeigename": "Oma", "anmeldename": "Oma", "rolle": "nutzer"})
    start = re.search(r"<code[^>]*>([^<]+)</code>", seite.text).group(1)
    oma = Browser(app)
    oma.anmelden("oma", start)
    assert oma.get("/tickets").headers["Location"] == "/passwort"
    csrf = oma.token("/passwort")
    assert oma.post("/tickets/neu", TICKET, csrf=csrf).headers["Location"] == "/passwort"
    for neu in ("kurz", start, "oma-12345678", "aaaaaaaaaaaa"):
        assert oma.post("/passwort", {"alt": start, "neu": neu, "neu2": neu}, csrf=csrf).status_code == 422
    neu = "Apfelkuchen-7"
    assert oma.post("/passwort", {"alt": start, "neu": neu, "neu2": neu}, csrf=csrf).status_code == 302
    assert oma.get("/tickets").status_code == 200
    assert Browser(app).anmelden("oma", start).status_code == 401


def test_passwortwechsel_meldet_andere_geraete_ab(app, anna):
    zweites = Browser(app)
    zweites.anmelden("anna")
    anna.post("/passwort", {"alt": PASSWORT, "neu": "Ganz-neues-77", "neu2": "Ganz-neues-77"})
    assert anna.get("/tickets").status_code == 200
    assert zweites.get("/tickets").status_code == 302


def test_abmelden_beendet_sitzung_auf_dem_server(anna, sql):
    token = anna.client.get_cookie("sitzung").value
    anna.post("/abmelden")
    anna.client.set_cookie("sitzung", token)
    assert anna.get("/tickets").headers["Location"] == "/anmelden"


def test_keine_standardkonten(tmp_path):
    from tickets import create_app
    from tickets.db import eine
    leer = create_app({"DATEN": str(tmp_path / "leer")})
    with leer.app_context():
        assert eine("SELECT count(*) FROM nutzer")[0] == 0


# --- CSRF, XSS, SQL ----------------------------------------------------------

def test_csrf_token_wird_ueberall_verlangt(app, chef, ticket, sql):
    for regel in app.url_map.iter_rules():
        if "POST" in regel.methods:
            pfad = regel.rule.replace("<int:nr>", str(ticket))
            for falsch in ("", "falsch", "ä"):
                assert chef.post(pfad, TICKET, csrf=falsch).status_code == 400, pfad
    assert sql("SELECT count(*) FROM tickets") == [(1,)]


def test_fremde_herkunft_wird_abgelehnt(anna):
    antwort = anna.post("/tickets/neu", TICKET, kopf={"Origin": "https://boese.example"})
    assert antwort.status_code == 400


def test_anmeldung_ohne_token(gast):
    daten = {"anmeldename": "anna", "passwort": PASSWORT}
    assert gast.client.post("/anmelden", data=daten).status_code == 400


def test_eingaben_werden_maskiert(anna, chef):
    boese = '<script>alert(1)</script>"><img src=x onerror=alert(1)>'
    nr = anna.post("/tickets/neu", TICKET | {"titel": boese, "beschreibung": boese}).headers["Location"]
    anna.post(nr + "/antwort", {"text": boese})
    chef.post(nr + "/notiz", {"notiz": boese})
    for seite in (anna.get("/tickets"), anna.get(nr), chef.get(nr), chef.get("/tickets"),
                  chef.get("/tickets", query_string={"q": boese})):
        assert seite.status_code == 200
        assert "<script>alert" not in seite.text and "<img" not in seite.text
        assert "&lt;script&gt;" in seite.text
        assert "script-src 'self'" in seite.headers["Content-Security-Policy"]


def test_sql_injection_in_suche_und_sortierung(chef, ticket, sql):
    boese = "' OR 1=1; DROP TABLE tickets; --"
    for feld in ("q", "ansicht", "sort", "richtung", "kategorie", "prioritaet", "ersteller", "seite"):
        assert chef.get("/tickets", query_string={feld: boese}).status_code == 200
    assert "Keine Tickets" in chef.get("/tickets", query_string={"q": boese}).text
    assert sql("SELECT count(*) FROM tickets") == [(1,)]


@pytest.mark.parametrize("feld, wert", [
    ("titel", ""), ("titel", "x" * 121), ("titel", "a\nb"), ("beschreibung", " "),
    ("beschreibung", "x" * 5001), ("beschreibung", "a\x00b"), ("kategorie", "99"),
    ("kategorie", "abc"), ("prioritaet", "sofort"),
])
def test_ungueltige_eingaben(anna, sql, feld, wert):
    antwort = anna.post("/tickets/neu", TICKET | {feld: wert})
    assert antwort.status_code == 422
    assert 'role="alert"' in antwort.text
    assert sql("SELECT count(*) FROM tickets") == [(0,)]


# --- Bilder ------------------------------------------------------------------

def bild(art="JPEG", groesse=(80, 40), **extra):
    aus = io.BytesIO()
    Image.new("RGB", groesse, "blue").save(aus, art, **extra)
    return aus.getvalue()


def hochladen(b, *dateien):
    return b.post("/tickets/neu", TICKET | {"bilder": [(io.BytesIO(i), n) for i, n in dateien]})


@pytest.mark.parametrize("inhalt, name", [
    (b"<script>alert(1)</script>", "bild.png"),
    (b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>", "bild.svg"),
    (b"MZ\x90\x00", "programm.exe"),
    (bild("GIF"), "bild.gif"),
    (bild()[:300], "abgeschnitten.jpg"),
    (b"", "leer.jpg"),
    (bild() + b"\0" * (5 * 1024 * 1024), "gross.jpg"),
])
def test_unerlaubte_dateien(anna, app, sql, inhalt, name):
    antwort = hochladen(anna, (inhalt, name))
    assert antwort.status_code == 422, antwort.text
    assert sql("SELECT count(*) FROM tickets") == [(0,)]
    from pathlib import Path
    assert not list((Path(app.config["DATEN"]) / "bilder").iterdir())


def test_zu_viele_bilder(anna):
    assert hochladen(anna, *[(bild(), f"{i}.jpg") for i in range(6)]).status_code == 422


def test_zu_viele_bildpunkte(anna):
    assert "zu viele Bildpunkte" in hochladen(anna, (bild("PNG", (6000, 6000)), "riesig.png")).text


def test_bild_wird_neu_gespeichert(anna):
    exif = Image.Exif()
    exif[0x0112] = 6                      # hochkant aufgenommen
    exif[0x010F] = "GEHEIMKAMERA"
    exif.get_ifd(0x8825)[2] = (52.0, 31.0, 0.0)  # Aufnahmeort
    inhalt = bild(exif=exif, comment=b"GEHEIMTEXT") + b"<script>GEHEIMANHANG</script>"
    assert hochladen(anna, (inhalt, "../../etc/pass<wd>.html")).status_code == 302
    antwort = anna.get("/anhaenge/1")
    assert antwort.mimetype == "image/jpeg"
    assert antwort.headers["X-Content-Type-Options"] == "nosniff"
    assert "sandbox" in antwort.headers["Content-Security-Policy"]
    assert "passwd.jpg" in antwort.headers["Content-Disposition"]
    assert b"GEHEIM" not in antwort.data
    neu = Image.open(io.BytesIO(antwort.data))
    assert not neu.getexif() and neu.size == (40, 80)


@pytest.mark.parametrize("art, typ", [("PNG", "image/png"), ("WEBP", "image/webp")])
def test_weitere_formate(anna, art, typ):
    assert hochladen(anna, (bild(art), "b." + art.lower())).status_code == 302
    assert anna.get("/anhaenge/1").mimetype == typ


def test_foto_mit_eingebettetem_zweitbild(anna):
    """Manche Handys legen eine Vorschau als zweites Bild in die Datei (MPO)."""
    aus = io.BytesIO()
    Image.new("RGB", (80, 40), "blue").save(
        aus, "MPO", save_all=True, append_images=[Image.new("RGB", (20, 10), "red")])
    assert hochladen(anna, (aus.getvalue(), "foto.jpg")).status_code == 302
    antwort = anna.get("/anhaenge/1")
    assert antwort.mimetype == "image/jpeg"
    neu = Image.open(io.BytesIO(antwort.data))
    assert (neu.format, neu.size, getattr(neu, "n_frames", 1)) == ("JPEG", (80, 40), 1)
    rot, _, blau = neu.getpixel((40, 20))
    assert blau > 200 and rot < 50


def test_zu_grosse_anfrage(anna):
    antwort = hochladen(anna, (b"\0" * 27 * 1024 * 1024, "x.jpg"))
    assert antwort.status_code == 413
