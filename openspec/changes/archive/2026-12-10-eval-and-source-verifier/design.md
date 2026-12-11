# Design

## Context

The repository already has six frontmatter-based knowledge files, a FastAPI `/chat` endpoint, and ten deterministic scenario definitions in `tests/test_challenge.py`. The new tools remain process-local and consume those existing boundaries.

## Goals / Non-Goals

**Goals:**

- Keep source checks independent of ingestion and classify common WAF/challenge responses without crashing.
- Reuse the ten scenario messages and `cliente1988` input for comparable live runs.
- Write compact, sanitized JSON suitable for manual review or later automation.

**Non-Goals:**

- No changes to agents, routing, API contracts, product retrieval, or production observability.
- No bypassing WAFs, retries that hide failures, or answer-quality scoring that claims human judgment.

## Decisions

- Use standard-library HTTP/file/JSON tooling plus the existing HTTP client rather than adding a scraping framework; this keeps scripts runnable from a checkout.
- Parse only `source_url` frontmatter and issue bounded GET requests. Classify challenge indicators from status, headers, and a short body sample; report other HTTP failures distinctly.
- Import `DDGS` from the maintained `ddgs` package only inside the existing bounded search worker. For supported weather locations, query Open-Meteo's keyless forecast endpoint with the resolved ISO date and treat its dated response as authoritative, falling back to `ddgs` when it cannot answer.
- Define the ten live cases in the runner from the documented challenge cases, call `/chat` sequentially, sleep between attempts, and record status, elapsed milliseconds, route/language/handoff/source counts, and a bounded error classification. Exclude request text, user ID, answer text, headers, and provider payloads.
- Write JSON through a temporary sibling file followed by replacement so interrupted writes do not leave a partial report.

## Risks / Trade-offs

- [Risk] Public pages may rate-limit or challenge automated requests → classify WAF results and continue, without attempting to evade controls.
- [Risk] Live model/provider behavior and dates are nondeterministic → preserve timestamps, status, latency, and compact outcome fields; leave qualitative review to operators.
- [Risk] Test definitions may evolve → keep the runner’s ten IDs aligned with the README/test contract and fail clearly if the expected count changes.
