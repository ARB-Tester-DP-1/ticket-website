"""Zwei Dinge passieren im selben Augenblick."""
import re
import threading

import pytest

from tickets import admin, anmeldung

from .conftest import GEHEIMNIS, PASSWORT, Browser, code

NEU = "Ganz-neues-77"


def test_zwei_admins_entmachten_sich_gegenseitig(app, chef, anna, sql, monkeypatch):
    sql("UPDATE nutzer SET rolle = 'admin' WHERE id = 2")
    sql("INSERT INTO zwei_faktor (nutzer_id, geheimnis, aktiv) VALUES (2, ?, 1)", GEHEIMNIS)
    # Beide haben die Rechtepruefung hinter sich, bevor einer schreibt
    treffen, original = threading.Barrier(2, timeout=10), admin.zeile

    def zeile(*angaben):
        treffen.wait()
        return original(*angaben)

    csrf = {b: b.token() for b in (chef, anna)}
    monkeypatch.setattr(admin, "zeile", zeile)
    antworten = []

    def entmachten(wer, wen):
        antworten.append(wer.post(f"/admin/nutzer/{wen}", {"anzeigename": "X", "rolle": "nutzer", "aktiv": "1"},
                                  csrf=csrf[wer]))

    threads = [threading.Thread(target=entmachten, args=a) for a in ((chef, 2), (anna, 1))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sql("SELECT count(*) FROM nutzer WHERE rolle = 'admin' AND aktiv = 1") == [(1,)]
    assert sorted(a.status_code for a in antworten) == [302, 422]
    assert any("Mindestens ein Admin" in a.text for a in antworten)


def test_ein_zweiter_admin_laesst_sich_weiter_entmachten(chef, sql):
    sql("UPDATE nutzer SET rolle = 'admin' WHERE id = 2")
    for daten in ({"rolle": "nutzer", "aktiv": "1"}, {"rolle": "admin"}):
        assert chef.post("/admin/nutzer/2", daten | {"anzeigename": "Anna"}).status_code == 302
        sql("UPDATE nutzer SET rolle = 'admin', aktiv = 1 WHERE id = 2")
    assert sql("SELECT rolle, aktiv FROM nutzer WHERE id = 1") == [("admin", 1)]


@pytest.fixture
def dazwischen(app, monkeypatch):
    """Fuehrt etwas aus, nachdem das Passwort geprueft, aber bevor die Anfrage fertig ist."""
    def einrichten(tun):
        original = anmeldung.passwort_stimmt

        def passwort_stimmt(gespeichert, eingabe):
            stimmt = original(gespeichert, eingabe)
            monkeypatch.setattr(anmeldung, "passwort_stimmt", original)
            tun()
            return stimmt

        monkeypatch.setattr(anmeldung, "passwort_stimmt", passwort_stimmt)
    return einrichten


def im_eigenen_thread(tun):
    """Im selben Thread wuerden sich beide Anfragen das g von Flask teilen."""
    def starten():
        t = threading.Thread(target=tun)
        t.start()
        t.join()
    return starten


def startpasswort_setzen(chef, seiten=None):
    """Setzt ein neues Startpasswort fuer anna, wenn das Ergebnis aufgerufen wird."""
    csrf = chef.token()

    def setzen():
        seite = chef.post("/admin/nutzer/2/startpasswort", csrf=csrf)
        if seiten is not None:
            seiten.append(seite.text)
    return im_eigenen_thread(setzen)


def test_anmeldung_waehrend_der_admin_ein_startpasswort_setzt(chef, gast, sql, dazwischen):
    dazwischen(startpasswort_setzen(chef))
    antwort = gast.anmelden("anna")
    assert sql("SELECT count(*) FROM sitzungen WHERE nutzer_id = 2") == [(0,)]
    assert antwort.status_code == 401
    assert gast.get("/tickets").headers["Location"] == "/anmelden"


def test_anmeldung_mit_zwei_faktor_waehrend_neuem_startpasswort(chef, gast, sql, dazwischen):
    sql("INSERT INTO zwei_faktor (nutzer_id, geheimnis, aktiv) VALUES (2, ?, 1)", GEHEIMNIS)
    dazwischen(startpasswort_setzen(chef))
    assert gast.anmelden("anna").status_code == 401
    assert sql("SELECT count(*) FROM anmeldung_offen WHERE nutzer_id = 2") == [(0,)]


def test_codeeingabe_waehrend_neuem_startpasswort(chef, gast, sql, monkeypatch):
    sql("INSERT INTO zwei_faktor (nutzer_id, geheimnis, aktiv) VALUES (2, ?, 1)", GEHEIMNIS)
    assert gast.anmelden("anna").headers["Location"] == "/anmelden/code"
    csrf, setzen, original = gast.token("/anmelden/code"), startpasswort_setzen(chef), anmeldung.zweifaktor.pruefen

    def pruefen(*angaben):
        original(*angaben)
        setzen()

    monkeypatch.setattr(anmeldung.zweifaktor, "pruefen", pruefen)
    assert gast.post("/anmelden/code", {"code": code()}, csrf=csrf).headers["Location"] == "/anmelden"
    assert sql("SELECT count(*) FROM sitzungen WHERE nutzer_id = 2") == [(0,)]


def test_eigener_passwortwechsel_waehrend_neuem_startpasswort(app, chef, anna, sql, dazwischen):
    """Das Startpasswort des Admins gewinnt, sonst gilt weiter ein Passwort, das er ersetzen wollte."""
    seiten = []
    dazwischen(startpasswort_setzen(chef, seiten))
    antwort = anna.post("/passwort", {"alt": PASSWORT, "neu": NEU, "neu2": NEU})
    assert antwort.status_code == 422 and "inzwischen geändert" in antwort.text
    assert Browser(app).anmelden("anna", NEU).status_code == 401
    start = re.search(r"<code[^>]*>([^<]+)</code>", seiten[0]).group(1)
    assert Browser(app).anmelden("anna", start).status_code == 302


def test_anmeldung_waehrend_eigenem_passwortwechsel(anna, gast, sql, dazwischen):
    csrf = anna.token()
    dazwischen(im_eigenen_thread(
        lambda: anna.post("/passwort", {"alt": PASSWORT, "neu": NEU, "neu2": NEU}, csrf=csrf)))
    assert gast.anmelden("anna").status_code == 401
    assert sql("SELECT count(*) FROM sitzungen WHERE nutzer_id = 2") == [(1,)]  # nur die eigene
