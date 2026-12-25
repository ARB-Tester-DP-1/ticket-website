# Lokal testen – ohne Raspberry Pi, ohne Docker

Die Website läuft auf dem eigenen PC mit Testdaten. Gebraucht werden **Python 3.12 oder neuer** und **Git**. Unter Windows bei der Python-Installation "Add python.exe to PATH" ankreuzen.

## Starten

### Linux und macOS

```bash
git clone https://github.com/ARB-Tester-DP-1/ticket-website.git
cd ticket-website/server/web
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=tickets TICKETS_SICHERE_COOKIES=0
flask testdaten
flask run
```

### Windows (PowerShell)

```powershell
git clone https://github.com/ARB-Tester-DP-1/ticket-website.git
cd ticket-website\server\web
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.in
$env:FLASK_APP = "tickets"; $env:TICKETS_SICHERE_COOKIES = "0"
flask testdaten
flask run
```

Unter Windows `requirements.in` verwenden: `requirements.txt` ist für Linux erzeugt, dort fehlt ein Paket, das nur Windows braucht.

`flask testdaten` zeigt vier Konten (`admin`, `anna`, `maria`, `peter`) mit zufälligen Startpasswörtern an. Danach <http://127.0.0.1:5000> öffnen.

`TICKETS_SICHERE_COOKIES=0` ist nur hier nötig, weil lokal kein HTTPS läuft. Auf dem Pi nie setzen.

## Ausprobieren

1. Als `anna` anmelden, Passwort ändern, Ticket mit Bild erstellen.
2. In einem privaten Fenster als `admin` anmelden und die Zwei-Faktor-Anmeldung einrichten (Authenticator-App nötig), dann antworten und den Status ändern.
3. Als `anna` die Antwort lesen und das Ticket als erledigt bestätigen.
4. Unter "Mein Konto > Design" ein anderes Design wählen.

## Tests

```bash
pip install -r requirements-dev.txt    # Windows: requirements-dev.in
python -m pytest -q
```

## Von vorn beginnen

Server mit `Strg + C` beenden, den Ordner `server/web/daten` löschen und `flask testdaten` erneut ausführen.

| Problem | Lösung |
|---|---|
| Nach der Anmeldung erscheint wieder die Anmeldung | `TICKETS_SICHERE_COOKIES=0` fehlt in diesem Terminal |
| "Die Datenbank enthält bereits Daten" | Testdaten sind schon da. Passwort neu setzen: `flask passwort-zuruecksetzen anna` |
| PowerShell blockiert `Activate.ps1` | `Set-ExecutionPolicy -Scope Process RemoteSigned` |
| Port 5000 ist belegt | `flask run --port 5001` |
