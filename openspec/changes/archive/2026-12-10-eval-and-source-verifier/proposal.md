# Proposal

## Why

Curated source URLs and live answer quality need repeatable checks outside the core service. Add small operators' tools now so source drift, WAF responses, scenario regressions, latency, and request outcomes are recorded consistently.

## What Changes

- Add `scripts/verify_sources.py` to validate every `source_url` in `data/knowledge_base/*.md`, reporting HTTP outcomes and treating WAF/challenge responses as non-fatal verification results.
- Add `scripts/run_live_eval.py` to execute the ten documented scenarios with a configurable delay and save sanitized telemetry to `reports/live_eval_results.json`.
- Replace deprecated `duckduckgo-search` with `ddgs` at the search adapter boundary.
- Add keyless Open-Meteo forecasts from `api.open-meteo.com` as an authoritative auxiliary weather source, with bounded search fallback.
- Add a top README paragraph linking to `openspec/` and the change artifacts.
- Do not alter core orchestration or API behavior.

## Capabilities

### New Capabilities

- `evaluation-and-source-verification`: Repeatable source validation and live scenario evaluation with durable, reviewable results.

### Modified Capabilities

None.

## Impact

New standalone Python scripts, the generated `reports/` output, search dependency/source updates, weather regression tests, and README documentation. No production endpoint or orchestration contract changes.
