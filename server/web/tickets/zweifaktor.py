"""Zwei-Faktor-Anmeldung mit Einmalcodes (TOTP, RFC 6238) und Ersatzcodes."""
import base64
import hashlib
import hmac
import re
import secrets
import time
from datetime import timedelta
from urllib.parse import quote

import segno

from .db import db, eine, jetzt, transaktion
from .regeln import Eingabefehler

SCHRITT = 30            # Sekunden
ANZAHL_ERSATZCODES = 8
# Zaehlt ueber alle Geraete. So weit kommt nur, wer das Passwort kennt.
MAX_FALSCHE_CODES = 10
SPERRE_CODES = timedelta(hours=24)


def einmalcode(geheimnis, schritt):
    wert = hmac.digest(base64.b32decode(geheimnis), schritt.to_bytes(8, "big"), "sha1")
    ab = wert[-1] & 15
    return f"{(int.from_bytes(wert[ab:ab + 4], 'big') & 0x7FFFFFFF) % 1_000_000:06}"


def _passender_schritt(geheimnis, code, letzter):
    """Erlaubt 30 Sekunden Abweichung der Uhren und jeden Code nur einmal."""
    mitte = int(time.time()) // SCHRITT
    for schritt in (mitte - 1, mitte, mitte + 1):
        if schritt > letzter and hmac.compare_digest(einmalcode(geheimnis, schritt), code):
            return schritt
    return None


def _sauber(eingabe):
    return re.sub(r"[\s-]", "", eingabe).lower()[:50]


def _hash(code):
    return hashlib.sha256(code.encode()).hexdigest()


def pruefen(nutzer_id, eingabe):
    """Prueft Einmal- oder Ersatzcode. Wirft Eingabefehler, wenn er nicht gilt."""
    code = _sauber(eingabe)
    with transaktion() as con:
        con.execute("DELETE FROM codeversuche WHERE zeitpunkt <= ?", (jetzt(-SPERRE_CODES),))
        gesperrt = con.execute("SELECT count(*) FROM codeversuche WHERE nutzer_id = ?",
                               (nutzer_id,)).fetchone()[0] >= MAX_FALSCHE_CODES
        gueltig = False
        if not gesperrt:
            z = con.execute("SELECT * FROM zwei_faktor WHERE nutzer_id = ? AND aktiv = 1",
                            (nutzer_id,)).fetchone()
            if z and re.fullmatch(r"[0-9]{6}", code):
                schritt = _passender_schritt(z["geheimnis"], code, z["letzter_schritt"])
                if schritt:
                    con.execute("UPDATE zwei_faktor SET letzter_schritt = ? WHERE nutzer_id = ?",
                                (schritt, nutzer_id))
                    gueltig = True
            elif z:
                gueltig = con.execute("DELETE FROM ersatzcodes WHERE nutzer_id = ? AND code_hash = ?",
                                      (nutzer_id, _hash(code))).rowcount == 1
            if not gueltig:
                con.execute("INSERT INTO codeversuche (nutzer_id, zeitpunkt) VALUES (?, ?)",
                            (nutzer_id, jetzt()))
    if gesperrt:
        raise Eingabefehler("Zu viele falsche Codes. Bitte morgen erneut versuchen oder den Admin fragen.")
    if not gueltig:
        raise Eingabefehler("Der Code ist falsch oder abgelaufen.")


def vorbereiten(nutzer_id):
    """Liefert das noch nicht bestaetigte Geheimnis und legt es bei Bedarf an."""
    db().execute("INSERT OR IGNORE INTO zwei_faktor (nutzer_id, geheimnis) VALUES (?, ?)",
                 (nutzer_id, base64.b32encode(secrets.token_bytes(20)).decode()))
    z = eine("SELECT geheimnis FROM zwei_faktor WHERE nutzer_id = ? AND aktiv = 0", nutzer_id)
    return z["geheimnis"] if z else None


def einschalten(nutzer_id, eingabe, token_hash):
    """Bestaetigt die Einrichtung, meldet andere Geraete ab und liefert die Ersatzcodes."""
    # Ohne leicht verwechselbare Zeichen, je etwa 59 Bit
    zeichen = "abcdefghijkmnpqrstuvwxyz23456789"
    codes = ["-".join("".join(secrets.choice(zeichen) for _ in range(4)) for _ in range(3))
             for _ in range(ANZAHL_ERSATZCODES)]
    with transaktion() as con:
        z = con.execute("SELECT geheimnis FROM zwei_faktor WHERE nutzer_id = ? AND aktiv = 0",
                        (nutzer_id,)).fetchone()
        schritt = _passender_schritt(z["geheimnis"], _sauber(eingabe).encode("ascii", "replace").decode(), 0) \
            if z else None
        if schritt is None:
            raise Eingabefehler("Der Code ist falsch oder abgelaufen.")
        con.execute("UPDATE zwei_faktor SET aktiv = 1, letzter_schritt = ? WHERE nutzer_id = ?",
                    (schritt, nutzer_id))
        con.execute("DELETE FROM ersatzcodes WHERE nutzer_id = ?", (nutzer_id,))
        con.executemany("INSERT INTO ersatzcodes (nutzer_id, code_hash) VALUES (?, ?)",
                        [(nutzer_id, _hash(_sauber(c))) for c in codes])
        con.execute("DELETE FROM anmeldung_offen WHERE nutzer_id = ?", (nutzer_id,))
        con.execute("DELETE FROM sitzungen WHERE nutzer_id = ? AND token_hash <> ?", (nutzer_id, token_hash))
    return codes


def entfernen(con, nutzer_id):
    for tabelle in ("zwei_faktor", "ersatzcodes", "codeversuche", "anmeldung_offen"):
        con.execute(f"DELETE FROM {tabelle} WHERE nutzer_id = ?", (nutzer_id,))


def qrcode(geheimnis, name):
    ziel = f"otpauth://totp/IT-Tickets:{quote(name)}?secret={geheimnis}&issuer=IT-Tickets"
    return segno.make(ziel, error="m", micro=False).svg_inline(scale=5, border=4, dark="#000", light="#fff")
