"""Zugriff auf SQLite. Alle Abfragen verwenden Platzhalter."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import current_app, g

KATEGORIEN = ("Netzwerk", "Computer", "Drucker", "Smart Home", "Sonstiges")


def jetzt(versatz=timedelta()):
    return (datetime.now(timezone.utc) + versatz).isoformat(timespec="microseconds")


def verbinden(pfad):
    # autocommit: Transaktionen werden ausschliesslich ueber transaktion() gesteuert
    con = sqlite3.connect(pfad, isolation_level=None, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    # SQLite kennt Gross-/Kleinschreibung nur fuer ASCII, nicht fuer Umlaute
    con.create_function("klein", 1, lambda t: str(t).casefold(), deterministic=True)
    return con


def db():
    if "db" not in g:
        g.db = verbinden(datenbankpfad())
    return g.db


def datenbankpfad():
    return Path(current_app.config["DATEN"]) / "tickets.sqlite3"


def schliessen(_fehler=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


@contextmanager
def transaktion():
    con = db()
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def eine(sql, *werte):
    return db().execute(sql, werte).fetchone()


def alle(sql, *werte):
    return db().execute(sql, werte).fetchall()


def einrichten(app):
    """Legt Ordner, Tabellen und beim ersten Start die Kategorien an."""
    daten = Path(app.config["DATEN"])
    (daten / "bilder").mkdir(parents=True, exist_ok=True)
    con = verbinden(daten / "tickets.sqlite3")
    try:
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript((Path(__file__).parent / "schema.sql").read_text("utf-8"))
        con.execute("BEGIN IMMEDIATE")
        if con.execute("PRAGMA user_version").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO kategorien (name, reihenfolge) VALUES (?, ?)",
                [(name, (i + 1) * 10) for i, name in enumerate(KATEGORIEN)],
            )
            con.execute("PRAGMA user_version = 1")
        con.execute("COMMIT")
    finally:
        con.close()
