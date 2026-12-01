# ==============================================================================
# NEXORA Backend — Multi-Stage Production Dockerfile (P14-3)
# Non-root Python 3.12 runtime serving FastAPI + LangGraph Agent Orchestrator
# ==============================================================================

# --- Stage 1: Dependency Builder ---
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# --- Stage 2: Hardened Non-Root Runtime ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    HOST="0.0.0.0" \
    PORT="8000"

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated unprivileged system user (UID/GID 10001)
RUN addgroup --system --gid 10001 nexora \
    && adduser --system --uid 10001 --ingroup nexora --no-create-home nexora

COPY --from=builder /opt/venv /opt/venv
COPY --chown=nexora:nexora backend/ ./backend/
COPY --chown=nexora:nexora agents/ ./agents/
COPY --chown=nexora:nexora rag/ ./rag/
COPY --chown=nexora:nexora memory/ ./memory/
COPY --chown=nexora:nexora integrations/ ./integrations/
COPY --chown=nexora:nexora database/ ./database/
COPY --chown=nexora:nexora sample_data/ ./sample_data/

USER nexora

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
