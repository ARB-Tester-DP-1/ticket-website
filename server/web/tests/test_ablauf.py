import io
import re
import tarfile

import pytest

from .conftest import TICKET


def angaben(chef, nr, **neu):
    """Sendet das Formular wie der Browser: alle Werte samt bisherigem Stand."""
    seite = chef.get(f"/tickets/{nr}").text
    alt = dict(re.findall(r'name="alt_(\w+)" value="([^"]*)"', seite))
    daten = {"titel": alt["titel"], "status": alt["status"], "prioritaet": alt["prioritaet"],
             "kategorie": alt["kategorie_id"]} | {"alt_" + k: v for k, v in alt.items()}
    return daten | neu


def stand(sql):
    return sql("SELECT status, bestaetigt_am IS NOT NULL FROM tickets")[0]


def test_vollstaendiger_ablauf(anna, chef, ticket, sql):
    pfad = f"/tickets/{ticket}"
    assert 'class="neu"' in chef.get("/tickets").text
    chef.get(pfad)
    assert 'class="neu"' not in chef.get("/tickets").text

    chef.post(pfad + "/antwort", {"text": "Seit wann?", "status": "wartet auf Rückmeldung"})
    assert stand(sql) == ("wartet auf Rückmeldung", 0)
    assert 'class="neu"' in anna.get("/tickets").text
    assert "Seit wann?" in anna.get(pfad).text
    assert 'class="neu"' not in anna.get("/tickets").text

    anna.post(pfad + "/antwort", {"text": "Seit gestern"})
    assert stand(sql) == ("in Arbeit", 0)

    chef.post(pfad + "/angaben", angaben(chef, ticket, status="erledigt"))
    assert stand(sql) == ("erledigt", 0)
    anna.post(pfad + "/abschluss", {"aktion": "besteht"})
    assert stand(sql) == ("offen", 0)

    anna.post(pfad + "/abschluss", {"aktion": "erledigt"})
    assert stand(sql) == ("erledigt", 1)
    assert "abgeschlossen" in anna.get(pfad).text
    assert anna.post(pfad + "/antwort", {"text": "Noch etwas"}).status_code == 422
    anna.post(pfad + "/abschluss", {"aktion": "besteht"})
    assert stand(sql) == ("erledigt", 1)

    chef.post(pfad + "/angaben", angaben(chef, ticket, status="offen"))
    assert stand(sql) == ("offen", 0)


def test_veraltetes_formular_ueberschreibt_nichts(anna, chef, ticket, sql):
    alt = angaben(chef, ticket, prioritaet="niedrig")
    anna.post(f"/tickets/{ticket}/abschluss", {"aktion": "erledigt"})
    chef.post(f"/tickets/{ticket}/angaben", alt)
    assert sql("SELECT status, prioritaet, bestaetigt_am IS NOT NULL FROM tickets") == [("erledigt", "niedrig", 1)]


def test_aenderungen_stehen_im_verlauf(anna, chef, ticket):
    chef.post(f"/tickets/{ticket}/angaben", angaben(chef, ticket, kategorie="3", titel="Neuer Titel"))
    seite = anna.get(f"/tickets/{ticket}").text
    assert "Kategorie: Netzwerk → Drucker" in seite and "Titel: WLAN langsam → Neuer Titel" in seite


def test_suche_filter_sortierung(anna, chef):
    for titel, prio, kat in (("Öffner klemmt", "niedrig", "5"), ("Drucker", "dringend", "3"), ("Lampe", "normal", "4")):
        anna.post("/tickets/neu", TICKET | {"titel": titel, "prioritaet": prio, "kategorie": kat})
    titel = lambda **p: re.findall(r'class="titel"><a[^>]*>([^<]+)', chef.get("/tickets", query_string=p).text)
    assert titel(q="öffner") == titel(q="ÖFFNER") == titel(q="#1") == ["Öffner klemmt"]
    assert titel(prioritaet="dringend") == titel(kategorie=3) == ["Drucker"]
    assert titel(sort="prioritaet") == ["Drucker", "Lampe", "Öffner klemmt"]
    assert titel(sort="prioritaet", richtung="auf") == ["Öffner klemmt", "Lampe", "Drucker"]
    assert titel(ansicht="erledigt") == [] and len(titel(ersteller=2)) == 3
    assert "Nicht erledigt (3)" in chef.get("/tickets").text


def test_seitenwahl(anna, sql):
    for i in range(51):
        sql("""INSERT INTO tickets (titel, beschreibung, kategorie_id, prioritaet, ersteller_id, erstellt_am, geaendert_am)
               VALUES (?, 'x', 1, 'normal', 2, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')""", f"T{i}")
    assert "Seite 1 von 2" in anna.get("/tickets").text
    assert anna.get("/tickets?seite=2").text.count('class="titel"') == 1
    assert anna.get("/tickets?seite=999").status_code == 200


def test_kategorien(chef, anna, ticket, sql):
    assert chef.post("/admin/kategorien", {"name": "Telefon", "reihenfolge": "5"}).status_code == 302
    assert chef.post("/admin/kategorien", {"name": "Telefon"}).status_code == 422
    # Deaktivierte Kategorie: am alten Ticket sichtbar, fuer neue gesperrt
    chef.post("/admin/kategorien", {"id": "1", "name": "Netzwerk", "reihenfolge": "10"})
    assert "Netzwerk" in anna.get(f"/tickets/{ticket}").text
    assert anna.post("/tickets/neu", TICKET).status_code == 422
    assert chef.post(f"/tickets/{ticket}/angaben", angaben(chef, ticket, prioritaet="normal")).status_code == 302
    for nr, in sql("SELECT id FROM kategorien WHERE id <> 2"):
        chef.post("/admin/kategorien", {"id": nr, "name": f"K{nr}", "reihenfolge": "1"})
    assert chef.post("/admin/kategorien", {"id": "2", "name": "Computer", "reihenfolge": "1"}).status_code == 422


@pytest.mark.parametrize("design", ["xp", "win95", "blau", "schlicht"])
def test_jeder_waehlt_sein_design(anna, bernd, design):
    assert "/design/xp/design.css" in anna.get("/tickets").text
    anna.post("/design", {"design": design})
    ziel = f"/design/{design}/design.css"
    assert ziel in anna.get("/tickets").text
    assert anna.get("/static" + ziel).status_code == 200
    assert "/design/xp/design.css" in bernd.get("/tickets").text
    anna.post("/abmelden")
    assert ziel in anna.get("/anmelden").text


def test_unbekanntes_design(anna):
    assert anna.post("/design", {"design": "../../x"}).status_code == 400


def test_befehle(app, sql):
    lauf = app.test_cli_runner()
    ergebnis = lauf.invoke(args=["admin-anlegen", "zweiter", "Zweiter Admin"])
    assert ergebnis.exit_code == 0 and re.search(r"Startpasswort: \w{4}-\w{4}-\w{4}", ergebnis.output)
    assert sql("SELECT rolle, passwort_aendern FROM nutzer WHERE anmeldename = 'zweiter'") == [("admin", 1)]
    assert lauf.invoke(args=["admin-anlegen", "zweiter"]).exit_code != 0
    assert lauf.invoke(args=["passwort-zuruecksetzen", "chef"]).exit_code == 0
    assert lauf.invoke(args=["testdaten"]).exit_code != 0  # nie in eine gefuellte Datenbank


def test_passwort_zuruecksetzen_nennt_die_aktivierung(app, sql):
    """Ob das Konto dabei aktiv werden soll, ist noch nicht entschieden (Issue 9, C5)."""
    lauf = app.test_cli_runner()
    assert "deaktiviert" not in lauf.invoke(args=["passwort-zuruecksetzen", "anna"]).output
    sql("UPDATE nutzer SET aktiv = 0 WHERE id = 2")
    assert "Das Konto war deaktiviert und ist jetzt wieder aktiv" in \
        lauf.invoke(args=["passwort-zuruecksetzen", "anna"]).output
    assert sql("SELECT aktiv FROM nutzer WHERE id = 2") == [(1,)]


def test_sicherung_und_wiederherstellung(app, anna, ticket, sql):
    from .test_rechte import png
    anna.post(f"/tickets/{ticket}/antwort", {"text": "Mit Bild", "bilder": (png(), "a.png")})
    lauf = app.test_cli_runner()
    sicherung = lauf.invoke(args=["sicherung"]).stdout_bytes
    with tarfile.open(fileobj=io.BytesIO(sicherung)) as tar:
        assert len(tar.getnames()) == 2
    sql("DELETE FROM anhaenge")
    sql("DELETE FROM kommentare")

    for kaputt in (b"", b"unsinn", sicherung[:len(sicherung) // 2]):
        ergebnis = lauf.invoke(args=["wiederherstellen"], input=kaputt)
        assert ergebnis.exit_code == 1 and "nichts geändert" in ergebnis.output
    assert sql("SELECT count(*) FROM kommentare") == [(0,)]

    ergebnis = lauf.invoke(args=["wiederherstellen"], input=sicherung)
    assert ergebnis.exit_code == 0, ergebnis.output
    assert sql("SELECT text FROM kommentare") == [("Mit Bild",)]
    assert anna.get("/tickets").status_code == 302  # Sitzungen sind nicht Teil der Sicherung
    anna.anmelden("anna")
    assert anna.get("/anhaenge/1").status_code == 200
