FROM nvidia/cuda:12.4.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# System deps: Python 3.12 + ffmpeg (required by librosa for webm/m4a/caf)
RUN apt-get update && apt-get install -y --no-install-recommends \
    software-properties-common && \
    add-apt-repository ppa:deadsnakes/ppa && \
    apt-get update && apt-get install -y --no-install-recommends \
    python3.12 python3.12-venv python3.12-dev python3-pip \
    ffmpeg libsndfile1 git curl && \
    ln -sf /usr/bin/python3.12 /usr/bin/python && \
    ln -sf /usr/bin/python3.12 /usr/bin/python3 && \
    rm -rf /var/lib/apt/lists/*

# Upgrade pip
RUN python -m ensurepip --upgrade && \
    python -m pip install --upgrade pip setuptools wheel

WORKDIR /app

# Install Python deps (layer cache)
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install -r /app/backend/requirements.txt

# Copy backend source
COPY backend/ /app/backend/
COPY alembic.ini /app/alembic.ini

# Data volume mount point
RUN mkdir -p /data
ENV DATA_DIR=/data

# Default env vars
ENV PRELOAD_TTS=true \
    PRELOAD_STT=true \
    PRELOAD_TTS_SIZE=1.7B \
    PRELOAD_STT_ENGINE=auto \
    LLM_BASE_URL="" \
    LLM_API_KEY="" \
    LLM_MODEL="" \
    LANGUAGEVOICE_SECRET=""

EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -sf http://localhost:8000/health || exit 1

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
