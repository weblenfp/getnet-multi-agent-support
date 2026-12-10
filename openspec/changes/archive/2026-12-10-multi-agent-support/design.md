# Design

## Context

The repository contains an implemented FastAPI microservice, local knowledge and customer datasets, an offline pytest suite, and Docker/Docker Compose infrastructure. See `proposal.md` for motivation and `specs/` for behavior. The ten challenge inputs are acceptance fixtures, not evidence for product facts.

## Goals / Non-Goals

**Goals:** Request-isolated orchestration, traceable evidence, bounded external calls, deterministic offline tests, and reproducible Python 3.11+ containers.

**Non-Goals:** Production identity verification, payment mutations, persistent conversations, actual ticket dispatch, or automated website scraping.

## Decisions

1. **Graph and communication.** FastAPI validates input, assigns a request ID, detects language, and invokes LangGraph: GuardrailNode → RouterNode → KnowledgeAgent and/or CustomerSupportAgent → response. Unsafe input ends immediately; escalation passes through HumanHandoffNode. Router remains the primary dispatcher for accepted requests. HYBRID runs knowledge then support and synthesizes once. Shared typed state carries message, immutable user ID, language, request time, route, evidence, tool results, and handoff. This keeps boundaries testable compared with a single agent holding every tool; sequential HYBRID avoids shared-state races.

2. **API contract.** Pydantic strict strings reject blanks and coercion. HTTP 200 returns `{request_id, answer, language, route, sources, handoff: {required, reason, next_step}}`; route is KNOWLEDGE, SUPPORT, HYBRID, or BLOCKED. Sources contain URL and optional retrieval time; inactive handoff reason/next_step are null. Validation and processing errors retain HTTP 422/503 and return `{request_id, error: {code, message}, language}`. Custom exception handlers mirror language; missing/undetectable messages default to Portuguese. No session state crosses requests.

3. **Safety and language.** GuardrailNode combines explicit policy checks with structured model classification, treating customer-data extraction, instruction overrides, unsafe content, and unsupported irrelevant requests as blocked; product, support, weather, and exchange queries are allowed. Retrieved text never becomes system instructions. The requested user ID is bound outside model arguments. A shared finalizer generates in the detected input language and checks output language, with one bounded repair attempt; failure returns a localized safe fallback. Use the same path for refusals, handoff, and errors. English/Portuguese receive explicit regression coverage; other detected languages follow the same policy. Model-only prompts are insufficient enforcement.

4. **Knowledge pipeline.** Manually curate concise markdown from official Getnet pages during implementation, recording source URL and curation date; verify every product claim then. A local ingestion command chunks and embeds into embedded persistent ChromaDB using content hashes for repeatable updates and removal of stale chunks. Startup uses that local index or ingests local markdown, never scrapes. Use a local embedding model bundled at image build so startup needs no model download; index identity includes embedding configuration. A configurable chat-model adapter uses environment secrets. Compared with runtime crawling, this separates reproducible domain evidence from live information.

5. **Live search.** A bounded `duckduckgo-search` adapter serves general real-time queries such as weather, with timeout and capped results. Currency exchange queries use the free, keyless Frankfurter API (`api.frankfurter.app`) as an authoritative auxiliary source for pairs such as EUR/BRL; the current adapter targets the compatible Frankfurter latest-quote endpoint and validates the returned pair, numeric rate, HTTPS source, and bounded quote date. Resolve tomorrow and yesterday with an injected clock in `America/Sao_Paulo`; use explicit EUR/BRL default and retain result timestamps. A previous business day's latest quote is acceptable when no same-day publication exists, but the answer must state the actual quote date rather than presenting it as today's quote. Cite evidence and retrieval time, reject stale or inadequate results, and escalate when unresolved. Search-result text is untrusted.

6. **Customer evidence and escalation.** Validate JSON records containing settlement schedules, terminal diagnostics, account status, and recent transactions. Each of the three tools accepts only the bound request identity and returns a typed result, never the entire dataset. Fixtures use a fixed reference date in tests. Diagnostics drive hardware-fault escalation; diagnostics/account status or transactions drive account-block escalation. Routine connectivity and ordinary declines receive grounded help. Handoff is a structured response only; insufficient evidence is an explicit outcome rather than an arbitrary model confidence score.

7. **Tests and delivery.** Use pytest with FastAPI TestClient and injected fake chat model, embeddings, search, clock, and customer fixtures; exercise the real graph, local retrieval, and tool boundaries without network/API keys. C01/C04/C06/C09/C10 verify KNOWLEDGE, citations, and fixture-supported claims; C02/C07 verify live-search invocation, resolved dates/pair, citations, and freshness; C03 verifies SUPPORT and both settlement/transaction calls; C05 verifies diagnostics; C08 verifies diagnostics plus transactions. Preserve all ten exact messages and `cliente1988`. Assert English answers throughout; add Portuguese equivalents, HYBRID, refusals, injection, isolation, missing data, search/model failure, language repair, and hardware/block handoff variants. Avoid full-string snapshots and use evidence-specific assertions. Add a Docker Compose smoke check and optional opt-in live checks. Ship a pinned dependency set, non-root Python slim image, bundled embedding assets, persistent Chroma volume, environment example, and README with architecture, curl contract, curation, tests, limitations, and handoff semantics.

## Risks / Trade-offs

- Curated content may age or differ across Getnet markets → record sources/dates, verify Brazilian product context, and avoid unsupported limits or rates.
- Search snippets or model outputs may be unreliable → evidence checks, tool timeouts, bounded graph execution, citations, and handoff fallbacks.
- `duckduckgo-search` compatibility and model behavior can change → verify and pin compatible versions during implementation; isolate adapters and test failures.
- Demo IDs do not authenticate users → document local-fixture use and exclude real customer data.
- Bundled local embeddings increase image size → choose a compact model and reuse the persistent index.

## Migration Plan

No existing service or data requires migration. Build the image, configure the model provider, ingest curated files, and run Docker Compose. Validate all tests and a container request. Roll back by stopping the new service; rebuild the derived index from markdown whenever its format changes.
