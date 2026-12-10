# Proposal

## Why

The Getnet challenge needs a reproducible service that answers product, current-information, and customer-specific questions. Explicit routing, grounded answers, and escalation make its behavior verifiable across the ten mandatory scenarios.

## What Changes

- Add Python 3.11+ FastAPI `POST /chat` with structured JSON responses and strict input-language mirroring.
- Orchestrate GuardrailNode, RouterNode, KnowledgeAgent, and CustomerSupportAgent through LangGraph shared state; support KNOWLEDGE, SUPPORT, HYBRID, and HumanHandoffNode.
- Retrieve curated Getnet markdown from `data/knowledge_base/` through ChromaDB; use `duckduckgo-search` for current information, without startup scraping.
- Add three read-only customer tools backed by `data/customers.json`, including `cliente1988`; escalate hardware faults, account blocks, and low confidence.
- Deliver deterministic pytest coverage for all ten challenge inputs, safety and failure cases, Dockerfile, Docker Compose, and README.

## Capabilities

### New Capabilities

- `chat-orchestration`: Validated chat API, safe routing, shared state, language mirroring, escalation, and observability.
- `knowledge-retrieval`: Curated Getnet RAG and cited real-time web answers.
- `customer-support`: Scoped customer tools and grounded settlement, diagnostics, and transaction assistance.

### Modified Capabilities

None; the repository contains OpenSpec configuration only.

## Impact

Introduces the application, local fixture data, tests, container configuration, and operational documentation. Dependencies include FastAPI, LangGraph, ChromaDB, `duckduckgo-search`, an environment-configured model provider, and pytest. Live payment integrations, production authentication, ticket-system integration, and startup website scraping are outside scope; user IDs are demo identifiers, not authentication.
