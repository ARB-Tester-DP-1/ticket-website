#!/usr/bin/env python3
"""Vergleicht die Pakete im Image mit der festgelegten Liste.

Aufruf: docker compose exec -T app pip freeze | pakete_pruefen.py"""
import re
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "server/web"


def pakete(text):
    """Name (vereinheitlicht) und Version jeder Zeile "name==version"."""
    return {re.sub(r"[-_.]+", "-", name).lower(): version
            for name, version in re.findall(r"^([A-Za-z0-9][\w.-]*)==([^\s;\\]+)", text, re.M)}


fest = pakete((WEB / "requirements.txt").read_text())
fehler = []


def vergleichen(wo, gefunden, vollstaendig):
    for name in sorted(fest.keys() | gefunden.keys() if vollstaendig else fest):
        if fest.get(name) != gefunden.get(name):
            fehler.append(f"{wo}: {name} ist {gefunden.get(name, 'nicht da')}, "
                          f"in requirements.txt {fest.get(name, 'nicht festgelegt')}")


image = pakete(sys.stdin.read())
if not image:
    fehler.append("Keine Pakete auf der Standardeingabe")
vergleichen("Image", image, True)
# Die Tests muessen dieselben Versionen verwenden, zusaetzlich kommt nur pytest dazu
vergleichen("requirements-dev.txt", pakete((WEB / "requirements-dev.txt").read_text()), False)
print("\n".join(fehler) or f"{len(fest)} Pakete stimmen überein")
sys.exit(1 if fehler else 0)
