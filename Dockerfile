FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLEXSTER_HOST=0.0.0.0 \
    PLEXSTER_PORT=8080 \
    PLEXSTER_CONFIG_PATH=/data/config.json \
    PLEXSTER_MUSIC_ROOT=/music

WORKDIR /app

COPY requirements-web.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-web.txt

COPY core ./core
COPY providers ./providers
COPY web ./web
COPY plexster_web.py config.example.json ./

RUN useradd --system --uid 1000 --home-dir /data --shell /usr/sbin/nologin plexster \
    && mkdir -p /data /music \
    && chown -R plexster:plexster /app /data /music

USER plexster

EXPOSE 8080
VOLUME ["/data", "/music"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PLEXSTER_PORT', '8080'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=4).read()"

CMD ["python", "plexster_web.py"]
