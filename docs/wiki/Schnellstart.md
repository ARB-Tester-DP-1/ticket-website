# Schnellstart

Drei Wege, je nachdem, was du vorhast.

## A – Auf dem PC ausprobieren

Python genügt, Docker und Pi sind nicht nötig: [LOKAL_TESTEN](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/LOKAL_TESTEN.md).

## B – Auf dem Pi installieren

1. Dem Pi in der FRITZ!Box eine feste Adresse geben.
2. Repository mit einem Deploy-Key holen: [Automatische Aktualisierung](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_AUTOUPDATE.md#einrichtung), Schritte 1 bis 3.
3. `.env` anlegen, starten, Admin-Konto anlegen: [Installation](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG.md).
4. Mit `betrieb/autoupdate-einrichten.sh` die Automatik einschalten.
5. [Sicherung](Sicherung.md) einrichten.

## C – Weiterentwickeln

1. Auf `dev` arbeiten, Tests laufen lassen, pushen.
2. Pull Request von `dev` nach `main` öffnen, Prüfungen abwarten, mergen.
3. Der Pi hat den neuen Stand kurz darauf.

Mehr dazu: [Mitwirken](Mitwirken.md).
