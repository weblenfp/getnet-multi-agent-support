# Tasks

## 1. Source verification

- [x] 1.1 Implement `scripts/verify_sources.py` to parse all knowledge-base `source_url` values, issue bounded HTTP checks, classify WAF/challenge responses, print per-source results, and set the documented exit status; verify with mocked success, HTTP error, malformed metadata, and WAF cases.
- [x] 1.2 Document the source-verification command and interpretation of WAF results in the README; verify the command and output fields are understandable from a clean checkout.

## 2. Live evaluation

- [x] 2.1 Implement `scripts/run_live_eval.py` with the ten C01–C10 inputs, configurable base URL/delay/output, sequential requests, sanitized telemetry, failure continuation, and atomic JSON replacement; verify with a local mocked API covering success and failure.
- [x] 2.2 Add the generated report directory handling and live-run usage notes to the README; verify a run writes valid JSON with exactly ten scenario IDs and no raw message or user ID.

## 3. Integration checks

- [x] 3.1 Run OpenSpec validation plus the existing deterministic test suite and verify no core orchestration files or API behavior changed.

## 4. Real-time weather source fix

- [x] 4.1 Replace the deprecated `duckduckgo-search` dependency/import with `ddgs` in direct and locked dependencies, preserving the bounded adapter behavior.
- [x] 4.2 Add the keyless Open-Meteo `api.open-meteo.com` forecast path as an authoritative auxiliary source, with `ddgs` fallback and Frankfurter-style evidence validation.
- [x] 4.3 Add regression tests for Open-Meteo URL/payload handling, authoritative weather evidence selection, fallback behavior, and run the full pytest suite.
