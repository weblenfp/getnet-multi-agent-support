# Tasks

## 1. Service foundation

- [x] 1.1 Scaffold the Python 3.11+ package, pin compatible FastAPI/LangGraph/ChromaDB/duckduckgo-search/model/pytest dependencies, and provide environment configuration; verify clean installation and imports.
- [x] 1.2 Implement typed request/response contracts, injectable clock/model/search/embedding boundaries, and strict input validation; add API tests for valid input, HTTP 422/503, and localized errors, and document the contract in README.

## 2. Knowledge evidence

- [x] 2.1 Curate official Getnet markdown for C01/C04/C06/C09/C10 with source URLs and curation dates; verify every expected product claim against the cited page and document the curation process.
- [x] 2.2 Implement local embeddings and repeatable Chroma ingestion/retrieval; test citations, repeat ingestion, changed/deleted content, missing evidence, and startup with all website access disabled; document index rebuilding.
- [x] 2.3 Implement bounded duckduckgo-search with date resolution, explicit EUR/BRL default, evidence freshness checks, and timeout handling; test C02/C07 against fake search and a fixed clock, and document source/time semantics.
- [x] 2.4 Implement KnowledgeAgent over retrieval and search adapters; verify C01/C02/C04/C06/C07/C09/C10 evidence-specific outcomes, untrusted-result handling, and insufficient-evidence handoff without network access.

## 3. Customer assistance

- [x] 3.1 Create validated demo `data/customers.json` records for `cliente1988` and the three read-only tools; test identity binding, missing fields/users, data isolation, and record-derived results; document the fixture schema and demo-only identity boundary.
- [x] 3.2 Implement CustomerSupportAgent settlement, connectivity, and decline flows; verify C03/C05/C08 tool selection and grounded answers with fixed-date fixtures, plus hardware-fault/account-block variants and missing-data handoff; document supported assistance.

## 4. Orchestration and response policy

- [x] 4.1 Implement shared request state, GuardrailNode, RouterNode, and LangGraph KNOWLEDGE/SUPPORT/HYBRID paths with execution bounds; test routing and zero specialist/tool execution on blocked requests, and document the graph in README.
- [x] 4.2 Implement HumanHandoffNode and common language-mirroring finalizer with bounded repair; test English/Portuguese normal, blocked, error, and handoff responses, mixed-language/default behavior, low evidence, and no false ticket-creation claims.
- [x] 4.3 Connect `POST /chat` to the graph and sanitized structured logs; run all ten exact mandatory inputs through TestClient with `cliente1988`, injected offline adapters, route/tool/evidence/language assertions, and a HYBRID case; verify concurrent requests do not share state or expose customer records in logs.

## 5. Containers and end-to-end verification

- [x] 5.1 Deliver non-root Dockerfile, docker-compose.yml, environment example, bundled embedding assets, and persistent index volume; verify image build, Compose configuration, offline local ingestion, restart persistence, and a container chat request; document exact setup/run commands.
- [x] 5.2 Complete README troubleshooting, architecture, API examples, test commands, ten-scenario mapping, external dependency failures, data limitations, and handoff semantics; verify documented commands and examples match the delivered service.
- [x] 5.3 Run the complete offline pytest suite and container smoke check; verify C01–C10 and safety/language/failure regressions pass, and record results plus any optional live-check prerequisites in README.
