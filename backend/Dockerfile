FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=prod \
    DATA_DIR=/data \
    PORT=8000 \
    ALLOW_PUBLIC_REGISTER=false \
    SEED_DEMO=false \
    EMBEDDINGS_BACKEND=local

WORKDIR /app

RUN groupadd --gid 10001 soa \
    && useradd --uid 10001 --gid soa --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin soa \
    && mkdir -p /data \
    && chown 10001:10001 /data

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --no-compile -r requirements.txt

COPY --chown=10001:10001 app ./app
COPY --chown=10001:10001 scripts ./scripts

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/api/health', timeout=2)"]

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
