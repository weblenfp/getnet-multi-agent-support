# Getnet Multi-Agent Support

Request-scoped customer support API built with Python 3.11+, FastAPI, LangGraph, and ChromaDB. Requirements live in [openspec/specs](openspec/specs/).

## Architecture

```text
GuardrailNode → RouterNode → KnowledgeAgent ───────┐
      │             │             │ (HYBRID)     │
      │             └─────→ CustomerSupportAgent ─┤
      └── blocked ───────────────→ ResponseFinalizer → JSON

KnowledgeAgent / CustomerSupportAgent exit:
  └─ insufficient evidence / safety escalation → HumanHandoffNode ─┘
```

The four specialist/routing nodes are:

- `RouterNode` classifies a request as `KNOWLEDGE`, `SUPPORT`, or `HYBRID`.
- `KnowledgeAgent` performs grounded product and live-information retrieval.
- `CustomerSupportAgent` uses read-only, user-bound customer tools for settlements, terminals, and transactions.
- `HumanHandoffNode` returns a structured escalation reason and next step when evidence is insufficient or a safe answer is unavailable.

`ResponseFinalizer` produces the typed response. There is no external ticket creation in this service.

### Deterministic and LLM boundaries

Pydantic validation, blank/length checks, route and tool wiring, prompt-injection filters, language detection, `user_id` binding, Sao Paulo relative-date resolution, URL freshness checks, WMO weather descriptions, source citation, and handoff policy are deterministic. LLM calls are limited to safety classification, intent routing, and grounded answer synthesis/verification. The finalizer rejects unsupported claims and can repair answer language before returning JSON.

## RAG and tools

The product knowledge path is explicit:

```text
Ingestion [curated MD + optional --fetch-urls]
  → Storage [ChromaDB]
  → Retrieval [semantic + Open-Meteo WMO / Frankfurter / ddgs]
  → Generation [ResponseFinalizer]
```

Curated Markdown under `data/knowledge_base/` is the default source of truth. Each file has `source_url`, `title`, and `curated_at` frontmatter. `python -m app.retrieval` is offline-safe and ingests those local files. `python -m app.retrieval --fetch-urls` opts into fetching each HTTPS `source_url` with Python's standard-library `urllib.request` and `html.parser`; scripts and page chrome are removed. HTTP 403/WAF, timeout, URL, decoding, or empty-content failures fall back to the local curated body while retaining the original `source_url` metadata.

ChromaDB stores local embeddings and metadata. Semantic retrieval returns the closest grounded chunks. Open-Meteo supplies weather forecasts with deterministic WMO descriptions, Frankfurter supplies `EUR/BRL` quotes, and `ddgs` supports bounded general search. These live tools are read-only and degrade to handoff when required data is unavailable.

### Prompt and read-only tool design

Prompts state the allowed scope, require answers to use only supplied evidence/tool results, treat retrieved text as untrusted data, and prohibit invented amounts, dates, fees, actions, or tickets. Customer tools receive the request-scoped `user_id` from the validated API request; the model cannot choose another identity. Tool payloads are sanitized before they enter `getnet.trace`.

## API and observability

- `POST /chat` accepts a non-empty message (maximum 8,000 characters) and non-empty `user_id` (maximum 128 characters). Extra fields are rejected.
- `GET /health` returns `{"status":"ok"}`.
- `GET /metrics` returns in-memory, thread-safe, PII-free totals: requests, counts by route, handoffs and handoff rate, HTTP error counts, and average/p95 latency in milliseconds. It intentionally excludes messages, user IDs, and request IDs.
- `GET /dashboard` serves an offline dark-mode observability dashboard that polls `/metrics` every three seconds.
- `getnet.trace` emits structured JSON for node timing, route, tool availability, and request completion. Logs omit raw messages, user IDs, financial values, and provider payloads.

For production, scrape `/metrics` behind the service boundary or export the same fields to the platform metrics backend. Alert on sustained 5xx/error-rate increases, p95 latency above the agreed SLO, handoff-rate changes, and zero traffic/health failures. Retain sanitized trace logs for correlation and audit, with access controls and bounded retention. The in-memory endpoint resets on process restart and is intended as a lightweight baseline, not a replacement for durable metrics storage.

## Quickstart

### Docker

```sh
cp .env.example .env                 # Set OPENAI_API_KEY and optional model/base URL
docker compose up --build -d
curl -s http://localhost:8000/health
curl -s http://localhost:8000/metrics
# Open http://localhost:8000/dashboard for the offline observability dashboard.
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the difference between Get Clássica and Get Smart?","user_id":"cliente1988"}'
docker compose down
```

The Docker runtime uses the local Markdown files and does not scrape URLs during startup because anti-bot/WAF blocks on the public portals would prevent the container from booting.
At build time, Hugging Face is attempted first; if it is rate-limited, the Dockerfile falls back to the official Qdrant GCS mirror and verifies offline loading. Pass an optional `HF_TOKEN` build argument with `HF_TOKEN=... docker compose build`.

### Local

```sh
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .
set -a && . ./.env && set +a
EMBEDDING_OFFLINE=false python -m app.retrieval
uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use `EMBEDDING_OFFLINE=false` only when preparing a missing local embedding model. Once cached, the normal runtime remains offline-safe.

## Verification

Run the complete offline suite with `.venv/bin/python -m pytest`. It covers the ten scenarios `C01`–`C10`, isolation, safety, language repair, source citations, trace privacy, URL ingestion/fallback, and `/metrics`.

Additional checks:

```sh
python3 scripts/verify_sources.py
python3 scripts/run_live_eval.py --delay 1
docker build -t getnet-support:local .
python3 scripts/container_smoke.py
```

`verify_sources.py` reports source reachability as `ok` or `waf` without scraping at API startup. `run_live_eval.py` runs `C01`–`C10` against a live server and writes sanitized results to `reports/live_eval_results.json`.

The scenario set includes product comparison, Porto Alegre weather, settlement timing, Pix, terminal connectivity, receivables advance, EUR/BRL, transaction decline diagnostics, crediário installments, and Payment Link. The intended outcomes exercise both specialist routes and the HYBRID path.
