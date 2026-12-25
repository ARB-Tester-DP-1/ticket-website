"""Läuft im Container "app": mehrere Threads wandeln große Fotos um, wie bei gleichzeitigen Uploads.

Aufruf: docker compose exec -T app python - < .github/scripts/speicher_pruefen.py
Ohne MALLOC_MMAP_THRESHOLD_ (Dockerfile) behält jeder Thread seinen Speicher, die Spitze liegt dann über 700 MB."""
import io
import resource
import sys
import threading

from PIL import Image

from tickets.bilder import _umwandeln

GRENZE_MB = 450
drehen = Image.Exif()
drehen[0x0112] = 6
datei = io.BytesIO()
Image.linear_gradient("L").resize((5999, 5999)).convert("RGB").save(datei, "JPEG", quality=30, exif=drehen)
sperre = threading.Lock()  # wie _nacheinander in bilder.py
fertig = []


def hochladen():
    for _ in range(2):
        with sperre:
            fertig.append(_umwandeln(datei.getvalue(), "bild")[0])


threads = [threading.Thread(target=hochladen) for _ in range(3)]
for t in threads:
    t.start()
for t in threads:
    t.join()
spitze = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
print(f"{len(fertig)} Bilder umgewandelt, Spitze {spitze} MB, erlaubt {GRENZE_MB} MB")
sys.exit(0 if len(fertig) == 6 and spitze < GRENZE_MB else 1)
