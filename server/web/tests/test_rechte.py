"""Wer darf was? Geprueft wird immer die Antwort des Servers, nicht die Oberflaeche."""
import io

import pytest
from PIL import Image

from .conftest import TICKET


def png():
    aus = io.BytesIO()
    Image.new("RGB", (20, 10), "red").save(aus, "PNG")
    return io.BytesIO(aus.getvalue())


def test_jede_seite_verlangt_anmeldung(app, gast):
    """Prueft alle Adressen der Anwendung, auch kuenftig hinzukommende."""
    offen = {"static", "gesund", "anmeldung.anmelden", "anmeldung.code"}
    for regel in app.url_map.iter_rules():
        if regel.endpoint in offen:
            continue
        pfad = regel.rule.replace("<int:nr>", "1")
        for methode in regel.methods & {"GET", "POST"}:
            antwort = gast.client.open(pfad, method=methode)
            assert (antwort.status_code, antwort.headers.get("Location")) == (302, "/anmelden"), pfad


def test_verwaltung_nur_fuer_admin(app, anna):
    pfade = [r for r in app.url_map.iter_rules() if r.rule.startswith("/admin")]
    assert len(pfade) >= 5
    for regel in pfade:
        pfad = regel.rule.replace("<int:nr>", "3")
        if "GET" in regel.methods:
            assert anna.get(pfad).status_code == 403, pfad
        if "POST" in regel.methods:
            assert anna.post(pfad, {"name": "x", "rolle": "admin"}).status_code == 403, pfad


def test_nutzer_sieht_nur_eigene_tickets(anna, bernd, chef, ticket):
    assert "WLAN langsam" in anna.get("/tickets").text
    assert "WLAN langsam" in chef.get("/tickets").text
    assert "WLAN langsam" not in bernd.get("/tickets").text
    # Filter der Admin-Uebersicht umgehen die Beschraenkung nicht
    assert "WLAN langsam" not in bernd.get("/tickets?ansicht=alle&ersteller=2&q=WLAN").text


def test_fremdes_ticket_wirkt_wie_nicht_vorhanden(bernd, ticket, sql):
    assert bernd.get(f"/tickets/{ticket}").status_code == 404
    assert bernd.get(f"/tickets/{ticket}").text == bernd.get("/tickets/9999").text
    assert bernd.post(f"/tickets/{ticket}/antwort", {"text": "Hallo"}).status_code == 404
    assert bernd.post(f"/tickets/{ticket}/abschluss", {"aktion": "erledigt"}).status_code == 404
    assert sql("SELECT count(*) FROM kommentare") == [(0,)]
    assert sql("SELECT status FROM tickets") == [("offen",)]


def test_bilder_nur_mit_zugriff_auf_ticket(anna, bernd, chef, gast):
    anna.post("/tickets/neu", TICKET | {"bilder": (png(), "foto.png")})
    assert anna.get("/anhaenge/1").status_code == 200
    assert chef.get("/anhaenge/1").status_code == 200
    assert bernd.get("/anhaenge/1").status_code == 404
    assert gast.get("/anhaenge/1").status_code == 302


def test_interne_notizen_bleiben_intern(anna, chef, ticket):
    anna.get(f"/tickets/{ticket}")  # holt die einmalige Meldung "wurde erstellt" ab
    vorher = anna.get(f"/tickets/{ticket}").text
    assert chef.post(f"/tickets/{ticket}/notiz", {"notiz": "GEHEIM-123"}).status_code == 302
    assert "GEHEIM-123" in chef.get(f"/tickets/{ticket}").text
    # Seite unveraendert: auch Datum und Ungelesen-Zaehler verraten nichts
    assert anna.get(f"/tickets/{ticket}").text == vorher
    assert 'class="neu"' not in anna.get("/tickets").text
    assert anna.post(f"/tickets/{ticket}/notiz", {"notiz": "x"}).status_code == 403


def test_nutzer_kann_angaben_nicht_aendern(anna, ticket, sql):
    daten = {"titel": "Neu", "status": "erledigt", "prioritaet": "dringend", "kategorie": "2"}
    assert anna.post(f"/tickets/{ticket}/angaben", daten).status_code == 403
    # Zusatzfelder in der Antwort werden ignoriert
    anna.post(f"/tickets/{ticket}/antwort", {"text": "Hallo", "status": "erledigt", "prioritaet": "dringend"})
    assert sql("SELECT titel, status, prioritaet FROM tickets") == [("WLAN langsam", "offen", "hoch")]


def test_ersteller_und_status_nicht_faelschbar(anna, sql):
    anna.post("/tickets/neu", TICKET | {"ersteller_id": "1", "ersteller": "1", "status": "erledigt"})
    assert sql("SELECT ersteller_id, status FROM tickets") == [(2, "offen")]


def test_admin_darf_fremdes_ticket_nicht_bestaetigen(chef, ticket):
    assert chef.post(f"/tickets/{ticket}/abschluss", {"aktion": "erledigt"}).status_code == 403


def test_entzogene_rechte_wirken_sofort(chef, anna, bernd, sql):
    # Deaktivieren meldet ab
    chef.post("/admin/nutzer/2", {"anzeigename": "Anna", "rolle": "nutzer"})
    assert anna.get("/tickets").headers["Location"] == "/anmelden"
    assert anna.anmelden("anna").status_code == 401
    # Rolle wird bei jeder Anfrage neu gelesen
    chef.post("/admin/nutzer/3", {"anzeigename": "Bernd", "rolle": "admin", "aktiv": "1"})
    assert bernd.get("/admin/nutzer").headers["Location"] == "/zwei-faktor"
    sql("INSERT INTO zwei_faktor (nutzer_id, geheimnis, aktiv) VALUES (3, 'A', 1)")
    assert bernd.get("/admin/nutzer").status_code == 200
    chef.post("/admin/nutzer/3", {"anzeigename": "Bernd", "rolle": "nutzer", "aktiv": "1"})
    assert bernd.get("/admin/nutzer").status_code == 403


def test_admin_kann_sich_nicht_selbst_aussperren(chef, sql):
    chef.post("/admin/nutzer/1", {"anzeigename": "Boss", "rolle": "nutzer"})
    assert sql("SELECT anzeigename, rolle, aktiv FROM nutzer WHERE id = 1") == [("Boss", "admin", 1)]


@pytest.mark.parametrize("nr", ["0", "9999", "99999999999999999999999"])
def test_unbekannte_nummern(chef, nr):
    for pfad in (f"/tickets/{nr}", f"/anhaenge/{nr}", f"/admin/nutzer/{nr}"):
        assert chef.get(pfad).status_code == 404
