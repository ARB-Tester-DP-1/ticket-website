FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FLASK_APP=tickets TICKETS_DATEN=/daten
# Grosse Bloecke nach dem Umwandeln eines Bildes sofort zurueckgeben. Sonst behaelt sie jeder
# Thread fuer sich, und der Speicherbedarf waechst auf ein Mehrfaches.
ENV MALLOC_MMAP_THRESHOLD_=1000000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY tickets tickets
# Eigener Benutzer ohne besondere Rechte
RUN useradd --system --uid 10001 --no-create-home tickets && install -d -o tickets -g tickets -m 700 /daten
USER tickets
VOLUME /daten
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/gesund', timeout=4)"]
# Ein Prozess mit wenigen Threads genuegt fuer einen Haushalt und schont den Pi
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "120", "--worker-tmp-dir", "/dev/shm", "--no-control-socket", "tickets:create_app()"]
