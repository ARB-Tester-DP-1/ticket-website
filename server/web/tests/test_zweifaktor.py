"""Zwei-Faktor-Anmeldung und Schutz gegen verteilte Angriffe."""
import base64
import re

import pytest

from tickets import anmeldung, zweifaktor
from tickets.db import jetzt

from .conftest import GEHEIMNIS, PASSWORT, TICKET, Browser, code


def eingeben(b, wert):
    return b.post("/anmelden/code", {"code": wert}, csrf=b.token("/anmelden/code"))


def einrichten(b):
    schluessel = re.search(r'<code class="wert">([^<]+)</code>', b.get("/zwei-faktor").text).group(1).replace(" ", "")
    seite = b.post("/zwei-faktor", {"passwort": PASSWORT, "code": code(geheimnis=schluessel)})
    return schluessel, re.findall(r"<li><code>([^<]+)</code>", seite.text)


@pytest.mark.parametrize("zeit, erwartet", [
    (59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (20000000000, "353130")])
def test_codes_nach_rfc_6238(zeit, erwartet):
    assert zweifaktor.einmalcode(base64.b32encode(b"12345678901234567890"), zeit // 30) == erwartet


def test_passwort_allein_genuegt_nicht(app, gast, sql):
    assert gast.anmelden("chef").headers["Location"] == "/anmelden/code"
    assert sql("SELECT count(*) FROM sitzungen") == [(0,)]
    for regel in app.url_map.iter_rules():
        if "GET" in regel.methods and regel.endpoint not in anmeldung.OFFEN:
            pfad = regel.rule.replace("<int:nr>", "1")
            assert gast.get(pfad).headers["Location"] == "/anmelden", pfad
    for falsch in ("", "000000", "abc", "ä", "١٢٣٤٥٦", code(-5), code(5)):
        assert eingeben(gast, falsch).status_code == 401, falsch
    assert eingeben(gast, code()).headers["Location"] == "/tickets"
    assert gast.get("/admin/nutzer").status_code == 200


def test_code_ohne_passwort_nutzlos(gast):
    assert gast.get("/anmelden/code").headers["Location"] == "/anmelden"
    antwort = gast.post("/anmelden/code", {"code": code()}, csrf=gast.token("/anmelden"))
    assert antwort.headers["Location"] == "/anmelden"


def test_code_gilt_nur_einmal(app):
    wert = code()
    for erwartet in (302, 401):
        b = Browser(app)
        b.anmelden("chef")
        assert eingeben(b, wert).status_code == erwartet


def test_frist_fuer_den_code(gast, sql):
    gast.anmelden("chef")
    sql("UPDATE anmeldung_offen SET laeuft_ab_am = ?", jetzt())
    assert gast.get("/anmelden/code").headers["Location"] == "/anmelden"


def test_sperre_nach_falschen_codes_ueber_alle_geraete(app, sql):
    for i in range(zweifaktor.MAX_FALSCHE_CODES):
        b = Browser(app, ip=f"203.0.113.{i}")
        b.anmelden("chef")
        assert "falsch oder abgelaufen" in eingeben(b, "abc").text
    b = Browser(app, ip="203.0.113.99")
    b.anmelden("chef")
    assert "Zu viele falsche Codes" in eingeben(b, code()).text
    sql("UPDATE codeversuche SET zeitpunkt = ?", jetzt(-zweifaktor.SPERRE_CODES))
    assert eingeben(b, code()).status_code == 302


def test_admin_muss_einrichten(app, gast, sql):
    sql("DELETE FROM zwei_faktor")
    gast.anmelden("chef")
    for pfad in ("/tickets", "/admin/nutzer", "/tickets/neu"):
        assert gast.get(pfad).headers["Location"] == "/zwei-faktor"
    csrf = gast.token("/zwei-faktor")
    assert gast.post("/tickets/neu", TICKET, csrf=csrf).headers["Location"] == "/zwei-faktor"
    assert gast.post("/zwei-faktor", {"code": "000000"}, csrf=csrf).status_code == 422


def test_nutzer_richtet_freiwillig_ein(app, anna, sql):
    zweites = Browser(app)
    zweites.anmelden("anna")
    assert "<svg" in anna.get("/zwei-faktor").text
    schluessel, codes = einrichten(anna)
    assert len(set(codes)) == zweifaktor.ANZAHL_ERSATZCODES
    assert anna.get("/tickets").status_code == 200
    assert zweites.get("/tickets").headers["Location"] == "/anmelden"  # andere Geraete abgemeldet
    assert schluessel not in anna.get("/zwei-faktor").text              # nie wieder sichtbar
    assert not {c.replace("-", "") for c in codes} & {h for h, in sql("SELECT code_hash FROM ersatzcodes")}
    # Jeder Ersatzcode genau einmal
    for erwartet in (302, 401):
        b = Browser(app)
        b.anmelden("anna")
        assert eingeben(b, codes[0].upper()).status_code == erwartet


def test_einschalten_nur_mit_passwort(anna, sql):
    """Sonst sperrt jemand an einer offen gelassenen Sitzung den Nutzer mit dem eigenen Handy aus."""
    schluessel = re.search(r'<code class="wert">([^<]+)</code>', anna.get("/zwei-faktor").text).group(1).replace(" ", "")
    richtig = {"code": code(geheimnis=schluessel)}
    aktiv = "SELECT aktiv FROM zwei_faktor WHERE nutzer_id = 2"
    assert "Passwort ist falsch" in anna.post("/zwei-faktor", richtig).text
    assert sql(aktiv) == [(0,)]
    # Dieselbe Sperre wie bei der Anmeldung: 5 Versuche
    for _ in range(4):
        assert "Passwort ist falsch" in anna.post("/zwei-faktor", richtig | {"passwort": "falsch"}).text
    assert "Zu viele Fehlversuche" in anna.post("/zwei-faktor", richtig | {"passwort": PASSWORT}).text
    assert sql(aktiv) == [(0,)]
    sql("DELETE FROM anmeldeversuche")
    assert anna.post("/zwei-faktor", richtig | {"passwort": PASSWORT}).status_code == 200
    assert sql(aktiv) == [(1,)]


def test_entfernen_nur_mit_passwort_und_code(app, chef, sql):
    sql("UPDATE zwei_faktor SET letzter_schritt = 0")
    for daten in ({"passwort": "falsch", "code": code()}, {"passwort": PASSWORT, "code": "000000"}):
        assert chef.post("/zwei-faktor", daten).status_code == 422
    assert chef.post("/zwei-faktor", {"passwort": PASSWORT, "code": code()}).status_code == 302
    assert chef.get("/admin/nutzer").headers["Location"] == "/zwei-faktor"
    assert GEHEIMNIS not in chef.get("/zwei-faktor").text.replace(" ", "")


def test_admin_hilft_bei_verlorenem_handy(app, chef, anna, sql):
    einrichten(anna)
    assert chef.post("/admin/nutzer/1/zwei-faktor").status_code == 400  # eigenes Konto nicht
    assert "Handy verloren" in chef.get("/admin/nutzer/2").text
    chef.post("/admin/nutzer/2/zwei-faktor")
    assert anna.get("/tickets").headers["Location"] == "/anmelden"
    assert anna.anmelden("anna").headers["Location"] == "/tickets"
    ausgabe = app.test_cli_runner().invoke(args=["zwei-faktor-entfernen", "chef"])
    assert ausgabe.exit_code == 0 and sql("SELECT count(*) FROM zwei_faktor") == [(0,)]


def test_startpasswort_hebt_zweiten_faktor_nicht_auf(chef, anna, app):
    einrichten(anna)
    seite = chef.post("/admin/nutzer/2/startpasswort")
    start = re.search(r"<code[^>]*>([^<]+)</code>", seite.text).group(1)
    assert Browser(app).anmelden("anna", start).headers["Location"] == "/anmelden/code"


def test_verteilter_angriff(app, anna):
    """Viele Adressen: neue Geraete gesperrt, das bekannte Geraet kommt weiter hinein."""
    anna.post("/abmelden")
    for i in range(anmeldung.VERSUCHE_GESAMT):
        assert Browser(app, ip=f"203.0.113.{i}").anmelden("anna", "falsch").status_code == 401
    fremd = Browser(app, ip="198.51.100.1")
    fremd.client.set_cookie("geraet", "ausgedacht")
    assert fremd.anmelden("anna").status_code == 429
    assert Browser(app, ip="198.51.100.2").anmelden("bernd").status_code == 302
    # Das Geraet einer anderen Person hilft nicht
    bernd = Browser(app, ip="198.51.100.3")
    bernd.anmelden("bernd")
    bernd.post("/abmelden")
    assert bernd.anmelden("anna").status_code == 429
    assert anna.anmelden("anna").status_code == 302


def test_keine_suchmaschinen_und_kleine_formulare(gast):
    assert "noindex" in gast.get("/anmelden").headers["X-Robots-Tag"]
    antwort = gast.post("/anmelden", {"anmeldename": "x" * 20_000}, csrf=gast.token("/anmelden"))
    assert antwort.status_code == 413
