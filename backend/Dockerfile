FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2 \
    TOKENIZERS_PARALLELISM=false \
    LANGSMITH_TRACING=false \
    LANGCHAIN_TRACING_V2=false \
    OPSPILOT_LANGSMITH_ENABLED=false

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-docker.txt .

RUN python -m pip install \
    --index-url https://download.pytorch.org/whl/cpu \
    torch==2.15.0+cpu

RUN python -m pip install -r requirements-docker.txt \
    && python -m pip check

RUN groupadd --gid 10001 opspilot \
    && useradd --uid 10001 --gid 10001 \
       --create-home opspilot

COPY --chown=opspilot:opspilot app ./app
COPY --chown=opspilot:opspilot migrations ./migrations
COPY --chown=opspilot:opspilot alembic.ini .

RUN mkdir -p uploads chroma_db model_cache logs \
    && chown -R opspilot:opspilot /app

USER opspilot

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
