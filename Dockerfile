FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/embeddings/huggingface \
    HF_HUB_DISABLE_XET=1 \
    EMBEDDING_CACHE=/opt/embeddings \
    EMBEDDING_OFFLINE=true \
    DATA_DIR=/app/data \
    CHROMA_PATH=/var/lib/getnet/chroma \
    ANONYMIZED_TELEMETRY=false
WORKDIR /app
COPY requirements.lock pyproject.toml ./
RUN pip install -r requirements.lock
COPY app ./app
RUN pip install --no-deps .
# All embedding assets are acquired at build time, never at startup.
RUN python -c "from pathlib import Path; from app.retrieval import LocalEmbeddings; LocalEmbeddings('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', Path('/opt/embeddings'), offline=False)"
COPY data ./data
RUN useradd --uid 10001 --create-home appuser \
    && mkdir -p /var/lib/getnet/chroma \
    && chown -R appuser:appuser /var/lib/getnet /opt/embeddings

FROM base AS test
COPY tests ./tests
USER appuser
RUN python -m pytest -p no:cacheprovider

FROM base AS runtime
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=60s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
