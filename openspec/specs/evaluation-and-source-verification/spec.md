# Evaluation and Source Verification Specification

## Purpose

Provides repeatable, standalone checks for curated source reachability and live quality evaluation without changing request orchestration.

## Requirements

### Requirement: Source verification reports every curated URL
`verify_sources.py` SHALL inspect every `source_url` in `data/knowledge_base/*.md`, perform an HTTP verification, and emit a per-file result with URL, status or error, and an overall exit status.

#### Scenario: Sources are reachable
- **WHEN** every source returns a non-challenge successful response
- **THEN** the command reports all source files and exits successfully

#### Scenario: A source is blocked by a WAF
- **WHEN** a source returns a recognizable challenge, access-denied, or WAF response
- **THEN** the command records a non-fatal `waf` result for that source, continues checking the remaining files, and does not treat the result as a verifier crash

### Requirement: Live evaluation covers the documented scenarios
`run_live_eval.py` SHALL execute all ten documented scenarios through the running chat API, preserve scenario IDs, and save one sanitized result per scenario to `reports/live_eval_results.json`.

#### Scenario: Evaluation completes
- **WHEN** the API is available and all ten requests are attempted with the configured delay
- **THEN** the report contains all ten IDs, response outcome, latency, and captured route/language/handoff/source summary without raw secrets or customer identifiers

#### Scenario: A request fails
- **WHEN** a scenario times out or receives an error
- **THEN** the report records that scenario's failure and timing, continues with later scenarios, and exits nonzero after writing the complete attempted report

### Requirement: Evaluation timing and output are controllable
The live runner SHALL support a configurable request delay and API target while defaulting to the documented local service and report path; repeated runs SHALL replace the report atomically enough to leave valid JSON.

#### Scenario: Operator changes delay and target
- **WHEN** the operator supplies CLI options for base URL, delay, or output path
- **THEN** requests use those values and the report is written to the selected path

### Requirement: Search uses the maintained DDGS package
The search adapter SHALL use the maintained `ddgs` package instead of the deprecated `duckduckgo-search` package, without changing its bounded process or five-result behavior.

#### Scenario: Dependency is installed
- **WHEN** the application environment is installed from the direct requirements
- **THEN** `ddgs` is available and the adapter imports `DDGS` from `ddgs`

### Requirement: Weather uses an authoritative keyless auxiliary source
For supported weather locations, the Knowledge Agent SHALL query the keyless Open-Meteo forecast API at `api.open-meteo.com` with the requested ISO date and preserve the dated forecast as evidence; search snippets remain a fallback when the auxiliary source cannot answer.

#### Scenario: Open-Meteo returns a dated forecast
- **WHEN** a weather request contains a supported location and resolved forecast date
- **THEN** the search adapter returns evidence sourced from `https://api.open-meteo.com/` containing that date, and the Knowledge Agent can accept it without weaker-source selection

#### Scenario: Open-Meteo is unavailable
- **WHEN** the keyless forecast request fails, times out, or does not contain the requested date
- **THEN** the adapter falls back to `ddgs` search and retains the existing bounded failure behavior
