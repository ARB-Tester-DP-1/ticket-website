#!/usr/bin/env python3
"""Prüft an der laufenden Seite: Langsame Verbindungen ohne Anmeldung blockieren sie nicht.

Aufruf: langsame_verbindungen.py ADRESSE PORT

Je Durchgang senden vier Verbindungen (so viele Threads hat gunicorn) ein Formular an
/anmelden und danach nur noch einzelne Bytes. /gesund muss trotzdem in 5 Sekunden antworten."""
import http.client
import socket
import ssl
import sys
import time

ADRESSE, PORT = sys.argv[1], int(sys.argv[2])
VERBINDUNGEN = 4
TLS = ssl.create_default_context()
TLS.check_hostname = False       # lokale CA
TLS.verify_mode = ssl.CERT_NONE

DURCHGAENGE = {
    # Name: (angekündigte Länge, davon sofort gesendet)
    "kleines Formular": (9_000, 0),
    "mehr als der Puffer von Caddy": (200_000, 70_000),
}


def langsam(laenge, sofort):
    s = TLS.wrap_socket(socket.create_connection((ADRESSE, PORT), timeout=10))
    s.sendall((f"POST /anmelden HTTP/1.1\r\nHost: {ADRESSE}:{PORT}\r\n"
               "Content-Type: application/x-www-form-urlencoded\r\n"
               f"Content-Length: {laenge}\r\n\r\n").encode() + b"a" * sofort)
    return s


def gesund():
    """Liefert Status und Dauer, bei Zeitüberschreitung den Fehler."""
    start = time.monotonic()
    try:
        c = http.client.HTTPSConnection(ADRESSE, PORT, timeout=5, context=TLS)
        c.request("GET", "/gesund")
        ergebnis = c.getresponse().status
        c.close()
    except OSError as f:
        ergebnis = f"{type(f).__name__}: {f}"
    return ergebnis, time.monotonic() - start


fehler = 0
for name, (laenge, sofort) in DURCHGAENGE.items():
    offen = [langsam(laenge, sofort) for _ in range(VERBINDUNGEN)]
    try:
        for _ in range(2):
            time.sleep(1)
            for s in offen:
                try:
                    s.sendall(b"a")
                except OSError:
                    pass  # vom Server beendet, auch recht
        ergebnis, dauer = gesund()
    finally:
        for s in offen:
            s.close()
    gut = ergebnis == 200 and dauer < 5
    fehler += not gut
    print(f"{'ok    ' if gut else 'FEHLER'} {name}: /gesund -> {ergebnis} nach {dauer:.1f} s")
    time.sleep(2)  # der Server bemerkt die geschlossenen Verbindungen
sys.exit(1 if fehler else 0)
