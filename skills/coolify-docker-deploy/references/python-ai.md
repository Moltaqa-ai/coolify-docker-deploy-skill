# Python API and AI Services Reference (Coolify)

Use this reference for FastAPI, Django, Flask, AI orchestration backends, RAG services, LiveKit voice workers, and Python background workers.

## Resource Baseline (Dev Server)

- **Python API (FastAPI / Django)**: `cpus: 1.0` (or `0.5` if lightweight), `mem_limit: 1g`, `mem_reservation: 512m`, `pids_limit: 256`
- **AI / Background Worker (Celery, ARQ, LiveKit agent)**: `cpus: 0.5` (or `0.25` for light Dev queues), `mem_limit: 512m` (bump to `1g` only if loading local embeddings/ONNX models)
- **Qdrant (only if self-hosted in Compose)**: `cpus: 0.5`, `mem_limit: 512m`, `mem_reservation: 256m`; prefer a shared Qdrant instance on Dev when possible.

## Worker Count Tuning (Prevent OOM Kills)

Each Uvicorn or Gunicorn worker duplicates Python process memory (and any loaded ML/tokenizer models).

- Under `cpus: 1.0` and `mem_limit: 1g`: run `--workers 1` (for AI services loading models or VAD/ONNX) or `--workers 2` (for pure I/O FastAPI services).
- Never use auto-calculated `2 * CPU + 1` worker formulas inside containers, because `os.cpu_count()` reads host cores, not the container CPU limit, causing immediate OOM kills.

## Multi-Stage Dockerfile (FastAPI / Python 3.12 Slim)

```dockerfile
# syntax=docker/dockerfile:1.7
# Stage 1: Builder
FROM python:3.12-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN groupadd -g 10001 appgroup \
    && useradd -u 10001 -g appgroup -s /sbin/nologin -M appuser

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup . .

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
```

## Healthcheck Without `curl`

`python:slim` images do not include `curl` or `wget`. Use Python's built-in `urllib.request`:

```yaml
healthcheck:
  test:
    [
      "CMD",
      "python",
      "-c",
      "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"
    ]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 30s
```

For non-HTTP background workers (Celery, LiveKit, queue consumers), check process liveness or a heartbeat file rather than an HTTP port.

## Python / AI Gotchas

- Always bind `--host 0.0.0.0` (never `127.0.0.1`) so Coolify Traefik can route traffic.
- Clean `apt` lists in the same `RUN` layer (`&& rm -rf /var/lib/apt/lists/*`).
- If using `uv` or `poetry`, export or install into `/opt/venv` in the builder stage and copy only `/opt/venv` to runtime.
- Keep `start_period: 45s` or `60s` if the AI service downloads or warms up weights on startup, otherwise Coolify marks the deploy unhealthy before boot completes.

## Private Packages with BuildKit Secrets

If `requirements.txt` installs from a private Git repo or private PyPI index, pass the token as a BuildKit secret instead of `ARG` or `ENV` so it never persists in image layers:

```dockerfile
RUN --mount=type=secret,id=pip_token \
    --mount=type=cache,target=/root/.cache/pip \
    PIP_EXTRA_INDEX_URL="https://token:$(cat /run/secrets/pip_token)@pypi.example.com/simple" \
    /opt/venv/bin/pip install -r requirements.txt
```
