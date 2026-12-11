# Getnet Multi-Agent Support

Python 3.11+ FastAPI service with request-scoped LangGraph orchestration.

Project requirements and implementation tasks are tracked in [OpenSpec](openspec/), including the current [evaluation and source-verification change](openspec/changes/archive/2026-12-10-eval-and-source-verifier/).

## API

`POST /chat` accepts exactly `{"message":"What is Getnet?","user_id":"cliente1988"}`.
Strings must be non-empty; message limit is 8,000 characters and user ID limit is 128.
A successful response includes `request_id`, `answer`, `language`, `route`, `sources`,
and `handoff: {required, reason, next_step}`. Inactive handoff fields are null.
Routes are KNOWLEDGE, SUPPORT, HYBRID, or BLOCKED. Refusals and handoffs use HTTP 200.
Validation failures use HTTP 422; processing dependency failures use HTTP 503.
Errors contain `request_id`, `error: {code, message}`, and `language`.
All responses include `X-Request-ID`. Identifiers, source titles and enum values remain stable;
user-facing prose mirrors the input language. Undetectable input defaults to Portuguese.
`GET /health` reports process health. Interactive schema: `/docs`.

## Curated evidence

`data/knowledge_base/*.md` contains paraphrased official material, manually reviewed
on 2026-12-10. Each file records `title`, `source_url`, `origin_url`, and `curated_at`.
The global `https://www.getnet.net/en/` links to Brazil's `site.getnet.com.br`;
Brazilian product pages supply the scenario-specific evidence. Review the cited
pages, update the prose and curation date, then rebuild the local index when facts
change. Source citations identify those original pages. No website is scraped at
startup. Product facts and demo customer records are separate evidence sources.

To check curated source reachability, run `python3 scripts/verify_sources.py`. It prints one JSON result per Markdown file; WAF or bot-challenge responses are reported as `waf` and do not crash the verifier, while malformed metadata and other HTTP failures produce a non-zero exit status.

## RAG and index lifecycle

Manually curated markdown → paragraph chunks → local multilingual embeddings →
persistent ChromaDB → nearest evidence → grounded model answer with citations.
The embedding model is `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.
It is downloaded during image build and loaded locally with downloads disabled at runtime.
For local setup, first run `EMBEDDING_OFFLINE=false python -m app.retrieval` once to
cache assets and ingest files; subsequent runs use `python -m app.retrieval` offline.
The ingestion command updates changed content and removes deleted chunks. Embedding
configuration identifies separate collections; delete the derived `.chroma` directory
only when a complete rebuild is needed. Markdown remains the source of truth.

## Live search

The Knowledge Agent uses the keyless Open-Meteo forecast API (`api.open-meteo.com`) as
an authoritative auxiliary source for supported weather locations, and invokes `ddgs`
for other current questions and as a weather fallback. Calls are capped at five results and the entire search
process is terminated after `SEARCH_TIMEOUT` seconds. Relative dates use an injected
clock in `America/Sao_Paulo`. An unspecified euro quote explicitly defaults to EUR/BRL.
Citations carry retrieval timestamps; source text must also contain the requested ISO
date to establish freshness. This conservative policy can hand off when snippets omit
dates even if the underlying page is current. It never substitutes retrieval time for
quote time. Search failure, stale results, or inadequate evidence produce a limitation
and human-handoff response. The search dependency is imported only behind this adapter
so provider changes remain localized.

## Customer records and tools

`data/customers.json` is synthetic demonstration data keyed by user ID. It is validated
on load: each record has `account_status` (active/blocked), settlement entries
(sale/deposit dates, decimal amount, currency, pending/paid), terminal diagnostics
(connectivity, hardware fault, supported steps), and recent transactions (date, amount,
status, recorded decline reason). Missing fields produce unavailable results.
The three read-only tools are `get_settlement_schedule`, `get_terminal_diagnostics`,
and `get_recent_transactions`. They receive their user identity from the request,
not from model-generated arguments, and never return another customer's data.
User IDs are demo selectors, not authentication; do not deploy this fixture service
with real customer data. No tool changes a payment, account, or terminal.
The bundled records cover 2026-12-08 through 2026-12-10; an inquiry outside those dates
must not be answered by shifting fixture dates or inventing settlements.

Settlement assistance consults schedules and transactions, distinguishes paid/pending
entries, and filters yesterday using the São Paulo request date. Connectivity assistance
uses diagnostic steps; declines use diagnostics and transaction records without inventing
an issuer's underlying reason. Diagnosed hardware faults, account blocks, and unavailable
customer evidence require human assistance. Handoff is a structured recommendation only:
no ticket is created and no human is automatically contacted.

## Orchestration and response policy

FastAPI validates the payload, assigns a request ID, and detects the dominant language.
GuardrailNode runs before the Router Agent, which dispatches accepted requests:

```text
GuardrailNode → RouterNode → KnowledgeAgent ───────┐
      │             │             │ (HYBRID)     │
      │             └─────→ CustomerSupportAgent ┤
      │                                         ↓
      │                               HumanHandoffNode (when needed)
      └── blocked ─────────────────────→ ResponseFinalizer → JSON
```

The four main agents are `RouterNode`, `KnowledgeAgent`, `CustomerSupportAgent`, and
`HumanHandoffNode`. They communicate through typed request-scoped LangGraph state: input,
bound identity, language, clock, route, evidence, customer results, and escalation.
`HumanHandoffNode` only populates the structured handoff contract; it stops before any
external ticket dispatch or human contact.
HYBRID runs knowledge then support and produces one response. No checkpointer or
cross-request conversation memory is used. The graph has a ten-step execution bound.
Guardrails combine deterministic unsafe/injection checks and a structured model policy
decision; irrelevant content is refused while weather and currency remain allowed.
Retrieved instructions are treated as untrusted data, not system prompts.

The finalizer requests evidence-grounded prose, validates citation indices, checks its
language, allows one translation repair, and asks a separate grounding check before
release. Insufficient evidence or failed language repair yields handoff. English,
Portuguese, and Spanish policy messages are local; other detected languages use verified
model translations with offline fail-safe prose for every detector language. Model calls are bounded by `MODEL_TIMEOUT` with no automatic retries.
The language detector uses domain-aware lexical hints plus deterministic `langdetect`;
short ambiguous messages default to Portuguese. These are defense-in-depth controls,
not a guarantee that an adversarial model or retrieval source can never cause an error.

## Observability and evaluation

Structured `getnet.trace` logs contain request ID, node, route, duration, and sanitized
tool/handoff outcomes. Raw messages, user identifiers, customer values, provider payloads,
and secrets are omitted. Request IDs link node events; tools emit availability only.
Regression checks cover the ten exact challenge messages with route, selected tools,
citations, date/pair, fixture-supported claims, and answer-language assertions. Track
routing accuracy, grounding/citation correctness, language compliance, handoff rate,
provider failures, and latency distributions during evaluation. A production rollout
would add authenticated identity, PII-reviewed telemetry export, load tests, alerts on
failure/latency spikes, and human review of sampled answers. No external monitoring
or ticket integration is enabled by this demo.

## Build, configure, and run

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`. The default chat model is
`gpt-4.1-mini`; `OPENAI_MODEL` and `OPENAI_BASE_URL` allow compatible providers.
The provider must support JSON-object responses and `max_completion_tokens`.
No key is needed for tests, health checks, or deterministic injection refusals.
Normal requests without a configured provider return a localized HTTP 503.

```sh
cp .env.example .env
# Edit .env to configure the provider.
docker compose config --quiet
docker compose up --build -d
curl http://localhost:8000/health
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"How does receivables advance work with Getnet?","user_id":"cliente1988"}'
docker compose logs chat
docker compose down
```

The image runs as UID 10001, bundles local multilingual embeddings, and stores the
index in the named `chroma` volume. Restarts reuse unchanged chunks. Build needs
internet access for Python packages and embedding assets; startup only reads local
curated markdown. Live model calls and search need outbound network access when used.
Change the curated data in the source tree and rebuild the image to update the corpus.
Do not add real customer data or secrets to the image. `docker compose down` preserves
the derived index; `docker compose down -v` also removes that disposable index.

For local development, use Python 3.12 (or another compatible Python 3.11+ runtime):

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
set -a
. ./.env
set +a
EMBEDDING_OFFLINE=false python -m app.retrieval
uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

All dependencies are pinned in `requirements.lock`; direct dependencies are recorded
in `pyproject.toml`. Re-resolve the lock deliberately when upgrading providers or libraries.

## Tests

```sh
.venv/bin/python -m pytest
# Run the same deterministic tests inside the built image:
docker build --target test -t getnet-support:test .
# Build the runtime image, then verify startup and chat without network access:
docker build -t getnet-support:local .
python3.12 scripts/container_smoke.py
```

The smoke script uses uniquely named disposable containers/volumes and cleans them up.
It verifies non-root execution, bundled offline embeddings, local ingestion, health,
chat refusal, missing-provider HTTP 503, and stable index IDs after restart. Pytest
uses the real graph, ChromaDB and customer tools, but substitutes a deterministic model,
lexical embedding test double, search, and clock. It needs no credentials or internet.
This suite proves orchestration and boundary behavior, not live-model answer quality.

Mandatory scenario coverage uses the exact English inputs and `cliente1988`:

- C01: Clássica/Smart comparison — RAG, supported comparison and citations.
- C02: Porto Alegre tomorrow — web search, resolved date/location, dated forecast.
- C03: yesterday's deposits — settlement and transaction tools, recorded pending date.
- C04: Pix receiving account — RAG, account requirement and conditions.
- C05: disconnected terminal — diagnostics and supported Wi-Fi steps.
- C06: anticipation — RAG, mechanism and fee qualifications.
- C07: euro today — web search, explicit EUR/BRL, dated source quote and citations.
- C08: decline error — diagnostics plus transactions, recorded reason only.
- C09: crediário — RAG, 48-installment ceiling and issuer qualification.
- C10: WhatsApp Payment Link — RAG, creation/sharing and product distinction.

Additional tests cover Portuguese/mixed input, localized errors/refusals/handoff,
language repair, model/search failures, stale results, injection, hardware/account
escalation, unknown customers, missing fields, HYBRID, concurrency, log privacy,
repeat ingestion, document updates/deletions, and embedding/index identity.

Optional live evaluation requires a configured provider key, internet, and the built
embedding cache. Submit the ten example requests and manually review answer correctness,
source relevance, language, latency and tool traces; dates and live values must match
that run. Search snippets without trustworthy date information are expected to hand off.
No paid provider call is made by the offline suite or smoke script.

For a repeatable live run against a started service, use `python3 scripts/run_live_eval.py --delay 1` (override `--base-url`, `--timeout`, or `--output` as needed). The runner creates the output directory and atomically writes `reports/live_eval_results.json` with `C01`–`C10`, status, latency, route/language, handoff, and source-count summaries. It continues after request failures and exits non-zero when any scenario fails; request text, user IDs, answers, headers, and provider payloads are not written to the report.

## Troubleshooting and limits

- A failed embedding download during build: check network access to Hugging Face and
  retry the build. Runtime intentionally refuses to download missing embedding assets.
- HTTP 503: check provider key, base URL, model support, timeout, and upstream status.
  Keys are read from environment and never logged. A health response alone does not
  certify provider availability.
- Frequent handoffs: inspect curated source coverage and curation dates; for current
  questions inspect whether search snippets include a trustworthy date/location/pair.
- No settlement for yesterday: the records are fixed demo data; do not treat them as
  real account information or silently rewrite their dates to match the wall clock.
- A non-root index-permission error: ensure the Chroma volume is writable by UID 10001.
- Getnet products and market-specific conditions can change. Curated content is a
  dated snapshot. Revalidate terms before relying on the service for a real decision.
- Customer identity is unauthenticated, and structured handoff is not ticket dispatch.
  Authentication, payment integrations, persistent conversations and production PII
  handling remain outside this challenge's scope.

## Verification record

Verified on 2026-12-10 using Python 3.12 on the host and in the Linux image:

- Host pytest: **67 passed**.
- Docker test-stage pytest: **67 passed**.
- Runtime image build and `docker compose config --quiet`: passed.
- Network-disabled runtime smoke: non-root execution, offline embedding load/local
  ingestion, health/chat responses, structured log privacy, and persistent restart passed.
- Published Compose endpoint: health, refusal contract, and localized missing-provider
  HTTP 503 passed; verification containers and disposable volumes were removed afterward.
- Real multilingual embeddings retrieved the expected curated source for all five
  mandatory product topics. Strict OpenSpec validation passed.

Live paid-model generation and real-time web-answer quality were not evaluated in these
checks; see optional live evaluation above. Configure a provider key before normal use.
