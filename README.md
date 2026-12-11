# Getnet Multi-Agent Support

Request-scoped multi-agent customer support API built with **Python 3.11+**, **FastAPI**, **LangGraph**, and **ChromaDB**.
Requirements, architectural decisions, and verifiable scenarios are documented in [OpenSpec](openspec/specs/) and the archived [evaluation & source-verification change](openspec/changes/archive/2026-12-10-eval-and-source-verifier/).

## Architecture

```text
GuardrailNode → RouterNode → KnowledgeAgent ───────┐
      │             │             │ (HYBRID)     │
      │             └─────→ CustomerSupportAgent ┤
      │                                         ↓
      │                               HumanHandoffNode (when needed)
      └── blocked ─────────────────────→ ResponseFinalizer → JSON
```

- **Orchestration:** Four core routing/specialist nodes (`RouterNode`, `KnowledgeAgent`, `CustomerSupportAgent`, and `HumanHandoffNode`) coordinate over typed, request-scoped state (`recursion_limit: 10`, zero cross-request memory). `HumanHandoffNode` only populates the structured handoff contract and stops before external ticket dispatch.
- **Deterministic vs. LLM boundaries:** Input validation (Pydantic), injection filtering, language detection, `user_id` binding, `America/Sao_Paulo` relative-date resolution, URL/freshness checks, and WMO weather code descriptions run deterministically; LLM calls handle intent routing, contextual policy checks, and grounded synthesis.

## API Contract

- **`POST /chat`** — Accepts `{"message": "<non-empty, <=8000 chars>", "user_id": "<non-empty, <=128 chars>"}` (extra fields rejected with `422`).
- **Response (`200 OK`):** Returns `request_id`, `answer` (in the input language; defaults to `pt`), `route` (`KNOWLEDGE | SUPPORT | HYBRID | BLOCKED`), `sources`, and `handoff: {required, reason, next_step}`.
- **Health & Docs:** `GET /health` and interactive OpenAPI at `/docs`. Upstream/model failures return `503`.

## Knowledge & Tools

| Layer | Source / Implementation | Notes |
| :--- | :--- | :--- |
| **Product RAG** | `data/knowledge_base/*.md` → ChromaDB | Pre-curated Getnet docs; `paraphrase-multilingual-MiniLM-L12-v2` runs offline at runtime (`EMBEDDING_OFFLINE=true`). |
| **Live Data** | Open-Meteo, Frankfurter API, `ddgs` | Open-Meteo (with WMO weather mapping) for weather, `api.frankfurter.dev` for `EUR/BRL`, `ddgs` (max 5 results) for general queries. |
| **Customer Tools** | `data/customers.json` (read-only) | `get_settlement_schedule`, `get_terminal_diagnostics`, and `get_recent_transactions` bound strictly to request `user_id`. |

## Security & Observability

- **Isolation & Guardrails:** Pydantic boundary validation, deterministic + LLM prompt-injection filtering, read-only customer tools bound strictly to request `user_id` (never model-supplied), and non-root container execution (`UID 10001`).
- **Sanitized Telemetry (`getnet.trace`):** Structured JSON logs correlate node execution, route, latency, and tool availability via `request_id` while omitting raw messages, user IDs, financial values, and provider payloads.

## Quickstart

### Docker (Recommended)

```sh
cp .env.example .env   # Set OPENAI_API_KEY (and optional OPENAI_BASE_URL / OPENAI_MODEL)
docker compose up --build -d
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the difference between Get Clássica and Get Smart?","user_id":"cliente1988"}'
docker compose down
```

### Local Development

```sh
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .
set -a && . ./.env && set +a
EMBEDDING_OFFLINE=false python -m app.retrieval
uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

## Verification & Scenarios

- **Offline Test Suite:** `.venv/bin/python -m pytest` (covers all 10 mandatory scenarios `C01`–`C10`, security/injection, language repair, isolation, and log privacy without external keys).
- **Container Smoke Test:** `docker build -t getnet-support:local . && python3.12 scripts/container_smoke.py`
- **Source & Live Evals:**
  - `python3 scripts/verify_sources.py` — Validates `source_url` reachability (`ok` / `waf`) without scraping at startup.
  - `python3 scripts/run_live_eval.py --delay 1` — Runs `C01`–`C10` against a live server and writes sanitized metrics to `reports/live_eval_results.json`.

| ID | Scenario | Route / Behavior |
| :--- | :--- | :--- |
| **C01** | Get Clássica vs. Get Smart | `KNOWLEDGE` — Curated RAG comparison + citations |
| **C02** | Weather in Porto Alegre tomorrow | `KNOWLEDGE` — Open-Meteo + WMO description + `America/Sao_Paulo` date |
| **C03** | Yesterday's sales deposit | `SUPPORT` — Settlement & transaction tools + relative date filter |
| **C04** | Pix receiving account | `KNOWLEDGE` — Curated RAG rules & conditions |
| **C05** | Terminal won't connect | `SUPPORT` — Wi-Fi diagnostic steps (no false handoff) |
| **C06** | Receivables advance | `KNOWLEDGE` — Curated RAG rules & fee qualifications |
| **C07** | Euro exchange rate today | `KNOWLEDGE` — Frankfurter `EUR/BRL` quote + date |
| **C08** | Transaction decline error | `SUPPORT` — Diagnostics + recorded `issuer_declined` reason only |
| **C09** | Crediário installments | `KNOWLEDGE` — Curated RAG (up to 48x + issuer rules) |
| **C10** | WhatsApp Payment Link | `KNOWLEDGE` — Curated RAG workflow & product distinction |