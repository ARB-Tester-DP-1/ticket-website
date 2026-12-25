"""aktualisieren.sh und wiederherstellen.sh mit echtem Git und Attrappen fuer docker und curl.

Ein Stand besteht hier nur aus der Datei "stand". Die Attrappe baut daraus ein "Image"
mit demselben Inhalt, so laesst sich pruefen, welcher Stand am Ende laeuft."""
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

BETRIEB = Path(__file__).parents[1]


class Pi:
    def __init__(self, tmp):
        self.werkstatt, self.ordner = tmp / "werkstatt", tmp / "pi"
        self.werkstatt.mkdir()
        self.git(self.werkstatt, "init", "-q", "-b", "pi")
        shutil.copytree(BETRIEB, self.werkstatt / "betrieb", ignore=shutil.ignore_patterns("tests"))
        (self.werkstatt / ".gitignore").write_text("/sicherungen/\n/attrappe/\n")
        (self.werkstatt / "server/caddy").mkdir(parents=True)
        (self.werkstatt / "server/caddy/Caddyfile").write_text("A\n")
        self.veroeffentlichen("A", caddy="2.11-alpine")
        self.git(tmp, "clone", "-q", "-b", "pi", str(self.werkstatt), str(self.ordner))
        self.attrappe = self.ordner / "attrappe"
        (self.attrappe / "image").mkdir(parents=True)
        for image in ("ittickets-app_latest", "caddy_2.11-alpine"):
            (self.attrappe / "image" / image).write_text("A\n")
        (self.attrappe / "laeuft").write_text("A\n")
        # Basis-Images sind frisch, die Automatik ist schon einmal gelaufen
        (self.ordner / ".git/ittickets-basis").touch()
        assert self.aktualisieren().returncode == 0
        self.aufraeumen()

    def git(self, ordner, *befehl):
        return subprocess.run(
            ["git", "-c", "user.name=test", "-c", "user.email=test@example.org", *befehl],
            cwd=ordner, check=True, capture_output=True, text=True).stdout.strip()

    def veroeffentlichen(self, name, caddy=None):
        if caddy:
            (self.werkstatt / "caddy-version").write_text(f"caddy:{caddy}\n")
        (self.werkstatt / "stand").write_text(name + "\n")
        self.git(self.werkstatt, "add", "-A")
        self.git(self.werkstatt, "commit", "-q", "-m", f"Stand {name}")

    def starten(self, skript, *angaben):
        umgebung = os.environ | {"ATTRAPPE": str(self.attrappe),
                                 "PATH": f"{BETRIEB / 'tests/attrappen'}:{os.environ['PATH']}"}
        return subprocess.Popen(["bash", f"betrieb/{skript}", *angaben], cwd=self.ordner, env=umgebung,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                start_new_session=True)

    def aktualisieren(self, *angaben):
        p = self.starten("aktualisieren.sh", *angaben)
        p.ausgabe = p.communicate(timeout=30)[0]
        return p

    def abbrechen(self, p):
        """kill -9 fuer das Skript und alles, was es gestartet hat, wie bei einem Stromausfall."""
        self.warten_auf_haenger()
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate(timeout=10)

    def abbrechen_bei(self, verhalten):
        self.verhalten(verhalten)
        self.abbrechen(self.starten("aktualisieren.sh"))

    def warten_auf_haenger(self):
        for _ in range(200):
            if (self.attrappe / "haengt").exists():
                (self.attrappe / "haengt").unlink()
                return
            time.sleep(0.05)
        pytest.fail("Das Skript kam nicht bis zur erwarteten Stelle")

    def verhalten(self, name):
        (self.attrappe / name).touch()

    def defekt(self, *namen):
        (self.attrappe / "defekt").write_text("".join(n + "\n" for n in namen))

    @property
    def protokoll(self):
        return (self.attrappe / "protokoll").read_text().splitlines()

    def aufraeumen(self):
        """Leert Protokoll und bisherige Sicherungen."""
        (self.attrappe / "protokoll").write_text("")
        for datei in self.sicherungen:
            datei.unlink()

    @property
    def sicherungen(self):
        return list((self.ordner / "sicherungen/vor-update").glob("*.tar.gz"))

    @property
    def laeuft(self):
        return (self.attrappe / "laeuft").read_text().strip()

    @property
    def dateien(self):
        """Welcher Stand im Projektordner liegt."""
        return (self.ordner / "stand").read_text().strip()

    def sicherung(self):
        datei = self.ordner / "sicherungen/x.tar.gz"
        datei.parent.mkdir(exist_ok=True)
        datei.write_bytes(b"x")
        return str(datei)


@pytest.fixture
def pi(tmp_path):
    return Pi(tmp_path)


def test_normaler_lauf(pi):
    pi.veroeffentlichen("B")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 0, lauf.ausgabe
    assert (pi.laeuft, pi.dateien) == ("B", "B")
    assert pi.protokoll.index("sicherung") < pi.protokoll.index("up B")
    assert len(pi.sicherungen) == 1
    # Danach ist nichts mehr zu tun
    pi.aufraeumen()
    assert pi.aktualisieren().returncode == 0
    assert pi.protokoll == []


def test_abbruch_beim_bauen(pi):
    pi.veroeffentlichen("B")
    pi.abbrechen_bei("bau-haengt")
    assert pi.laeuft == "A"
    lauf = pi.aktualisieren()
    assert lauf.returncode == 0, lauf.ausgabe
    assert (pi.laeuft, pi.dateien) == ("B", "B")


def test_abbruch_beim_start_eines_defekten_stands(pi):
    """Der defekte Stand laeuft schon. Der naechste Lauf muss trotzdem zu A zurueckfinden."""
    pi.veroeffentlichen("B")
    pi.defekt("B")
    pi.abbrechen_bei("start-haengt")
    assert pi.laeuft == "B"
    assert pi.aktualisieren().returncode == 1
    assert (pi.laeuft, pi.dateien) == ("A", "A")


def test_abbruch_bei_der_rueckkehr(pi):
    pi.veroeffentlichen("B")
    pi.defekt("B")
    p = pi.starten("aktualisieren.sh")
    for _ in range(2000):
        if "up B" in pi.protokoll:
            break
        time.sleep(0.002)
    pi.verhalten("start-haengt")  # trifft das "up" der Rueckkehr
    pi.abbrechen(p)
    (pi.attrappe / "laeuft").write_text("B\n")  # A war noch nicht gestartet
    pi.aktualisieren()
    assert (pi.laeuft, pi.dateien) == ("A", "A")
    # Danach gilt B als gescheitert, und es bleibt ruhig
    pi.aufraeumen()
    assert "bereits gescheitert" in pi.aktualisieren().ausgabe
    assert pi.protokoll == []


def test_baufehler_sperrt_nicht(pi):
    pi.veroeffentlichen("B")
    pi.verhalten("bau-scheitert")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 1 and (pi.laeuft, pi.dateien) == ("A", "A")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 0, lauf.ausgabe
    assert (pi.laeuft, pi.dateien) == ("B", "B")


def test_baufehler_verdraengt_keine_sicherungen(pi):
    """Beim Netzausfall folgt alle 10 Minuten ein neuer Versuch, aufgehoben werden nur 30 Sicherungen."""
    pi.veroeffentlichen("B")
    pi.verhalten("bau-scheitert")
    pi.aktualisieren()
    assert pi.sicherungen == []


def test_neue_caddy_version_ohne_netz_sperrt_nicht(pi):
    pi.veroeffentlichen("B", caddy="2.12-alpine")
    pi.verhalten("holen-scheitert")
    assert pi.aktualisieren().returncode == 1
    assert (pi.laeuft, pi.dateien) == ("A", "A")
    assert pi.aktualisieren().returncode == 0
    assert (pi.laeuft, pi.dateien) == ("B", "B")


def test_ohne_sicherung_keine_aktualisierung(pi):
    pi.veroeffentlichen("B")
    pi.verhalten("sicherung-scheitert")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 1 and "up B" not in pi.protokoll
    assert (pi.laeuft, pi.dateien) == ("A", "A")
    assert pi.aktualisieren().returncode == 0 and pi.laeuft == "B"


def test_startfehler_kehrt_zurueck_und_sperrt(pi):
    pi.veroeffentlichen("B")
    pi.defekt("B")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 1 and "Der bisherige Stand läuft wieder" in lauf.ausgabe
    assert (pi.laeuft, pi.dateien) == ("A", "A")
    # Derselbe Stand wird nicht erneut versucht
    pi.aufraeumen()
    lauf = pi.aktualisieren()
    assert lauf.returncode == 0 and "bereits gescheitert" in lauf.ausgabe
    assert pi.protokoll == []
    # ausser ausdruecklich
    pi.defekt()
    assert pi.aktualisieren("--erneut").returncode == 0
    assert pi.laeuft == "B"


def test_neuer_stand_nach_startfehler(pi):
    pi.veroeffentlichen("B")
    pi.defekt("B")
    pi.aktualisieren()
    pi.veroeffentlichen("C")
    assert pi.aktualisieren().returncode == 0
    assert (pi.laeuft, pi.dateien) == ("C", "C")


def test_basis_wird_woechentlich_erneuert(pi):
    os.utime(pi.ordner / ".git/ittickets-basis", (0, 0))
    assert pi.aktualisieren().returncode == 0
    assert "pull" in pi.protokoll and pi.laeuft == "A"
    pi.aufraeumen()
    pi.aktualisieren()
    assert pi.protokoll == []


def test_bestehender_pi_ohne_merkdatei(pi):
    """Der erste Lauf nach der Umstellung: Das bisherige Skript hat nichts notiert."""
    (pi.ordner / ".git/ittickets-laeuft").unlink(missing_ok=True)
    assert pi.aktualisieren().returncode == 0
    assert (pi.laeuft, pi.dateien) == ("A", "A")
    pi.aufraeumen()
    assert pi.aktualisieren().returncode == 0
    assert pi.protokoll == []


def test_abbruch_ohne_merkdatei(pi):
    (pi.ordner / ".git/ittickets-laeuft").unlink(missing_ok=True)
    pi.veroeffentlichen("B")
    pi.defekt("B")
    pi.abbrechen_bei("start-haengt")
    pi.aktualisieren()
    assert (pi.laeuft, pi.dateien) == ("A", "A")


def test_von_hand_geaendert(pi):
    pi.veroeffentlichen("B")
    (pi.ordner / "stand").write_text("von Hand\n")
    lauf = pi.aktualisieren()
    assert lauf.returncode == 1 and "von Hand geändert" in lauf.ausgabe
    assert pi.protokoll == [] and pi.laeuft == "A"


def test_keine_aktualisierung_waehrend_der_wiederherstellung(pi):
    pi.veroeffentlichen("B")
    pi.verhalten("einspielen-dauert")
    p = pi.starten("wiederherstellen.sh", pi.sicherung())
    pi.warten_auf_haenger()
    lauf = pi.aktualisieren()
    assert lauf.returncode == 0
    ausgabe = p.communicate(timeout=30)[0]
    assert p.returncode == 0, ausgabe
    protokoll = pi.protokoll
    assert protokoll[protokoll.index("einspielen beginnt") + 1:protokoll.index("einspielen fertig")] == []
    # Danach laeuft die Aktualisierung wieder
    assert pi.aktualisieren().returncode == 0 and pi.laeuft == "B"


def test_wiederherstellung_wartet_auf_die_aktualisierung(pi):
    pi.veroeffentlichen("B")
    pi.verhalten("bau-haengt")
    p = pi.starten("aktualisieren.sh")
    pi.warten_auf_haenger()
    w = pi.starten("wiederherstellen.sh", pi.sicherung())
    time.sleep(1)
    waehrenddessen = pi.protokoll
    os.killpg(p.pid, signal.SIGKILL)
    p.communicate(timeout=10)
    ausgabe = w.communicate(timeout=30)[0]
    assert "stop" not in waehrenddessen
    assert w.returncode == 0 and "einspielen fertig" in pi.protokoll, ausgabe
