FROM python:3.12-slim AS base
ARG HF_TOKEN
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
COPY scripts/prepare_embeddings.py /tmp/prepare_embeddings.py
# All embedding assets are acquired at build time, never at startup.
RUN set -eu; \
    if HF_TOKEN="${HF_TOKEN:-}" python -c "from pathlib import Path; from app.retrieval import LocalEmbeddings; LocalEmbeddings('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', Path('/opt/embeddings'), offline=False)"; then \
        echo 'Embedding model acquired from Hugging Face'; \
    else \
        echo 'Hugging Face acquisition failed; using the Qdrant GCS mirror'; \
        rm -rf /opt/embeddings/*; \
        python /tmp/prepare_embeddings.py; \
        HF_HUB_OFFLINE=1 EMBEDDING_OFFLINE=true python -c "from pathlib import Path; from app.retrieval import LocalEmbeddings; model = LocalEmbeddings('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', Path('/opt/embeddings'), offline=True); assert len(model.embed(['offline fallback verification'])[0]) == 384"; \
        rm -rf /tmp/prepare_embeddings.py /tmp/fastembed-mirror /tmp/fastembed-direct /tmp/fast-paraphrase-multilingual-MiniLM-L12-v2.tar.gz; \
    fi
COPY data ./data
COPY docker-entrypoint.sh /usr/local/bin/getnet-entrypoint
RUN chmod 755 /usr/local/bin/getnet-entrypoint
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
ENTRYPOINT ["/usr/local/bin/getnet-entrypoint"]
