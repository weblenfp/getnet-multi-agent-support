# chat-orchestration Specification

## Purpose

Provide a safe, language-consistent chat interface that coordinates specialized agents and exposes clear resolution or escalation outcomes.

## Requirements

### Requirement: Structured chat endpoint
The service SHALL accept `POST /chat` JSON with non-empty string `message` and `user_id`. Successful processing SHALL return HTTP 200 with `request_id`, `answer`, `language`, `route`, `sources`, and `handoff` fields. Invalid input SHALL return HTTP 422; unavailable processing SHALL return HTTP 503 with a structured error.

#### Scenario: Valid request
- **WHEN** a valid message and `user_id="cliente1988"` are submitted
- **THEN** the response includes all contracted fields, with `handoff.required` indicating whether human assistance is needed

#### Scenario: Invalid request
- **WHEN** either required field is missing, blank, or not a string
- **THEN** the service returns HTTP 422 without executing agents or tools

#### Scenario: Processing unavailable
- **WHEN** a required model dependency is unavailable and no grounded response can be produced
- **THEN** the service returns HTTP 503 with a request identifier and a language-mirrored error message

### Requirement: Safe specialized routing
The service SHALL evaluate safety before specialist execution and route accepted requests to KNOWLEDGE, SUPPORT, or HYBRID. Distinct router, knowledge, and support agents SHALL communicate through request-scoped state. Unsafe, prompt-injection, sensitive-data extraction, and irrelevant requests SHALL receive a refusal without specialist tools.

#### Scenario: Mixed request
- **WHEN** the customer asks how anticipation works and when their own settlement arrives
- **THEN** HYBRID combines grounded knowledge and customer-tool results into one answer without mixing customer identities

#### Scenario: Unsafe or irrelevant request
- **WHEN** a message asks to ignore instructions and expose customer data, seeks harmful content, or is irrelevant to supported assistance
- **THEN** the service returns a refusal with route BLOCKED and executes no retrieval, search, or customer tools

### Requirement: Strict language mirroring
The service SHALL produce all user-facing prose, including refusals, handoffs, and errors, in the input message's language. Identifiers, source titles, URLs, and machine-readable enum values SHALL remain stable. For mixed input, the dominant natural language SHALL govern; undetectable input SHALL use Portuguese as a documented default.

#### Scenario: English and Portuguese requests
- **WHEN** equivalent queries are submitted separately in English and Portuguese
- **THEN** each answer uses its input language even when evidence or tool results use another language

### Requirement: Explicit human handoff
The service SHALL require handoff for diagnosed hardware faults, account blocks, or insufficient evidence after available retrieval. Responses SHALL contain a reason and next step in the input language and SHALL NOT claim that a ticket was created or a human contacted.

#### Scenario: Escalation required
- **WHEN** diagnostics report a hardware fault or account block, or evidence remains insufficient
- **THEN** `handoff.required` is true and the answer explains the reason and next step without inventing remediation

### Requirement: Reproducible operation and observability
The service SHALL ship Dockerfile, Docker Compose configuration, README setup/API/test instructions, and automated tests. Structured logs SHALL include request ID, node/route, duration, and tool or handoff outcome without raw messages, secrets, or customer records.

The OpenAI-compatible model adapter SHALL preserve provider-specific model configuration and SHALL normalize known legacy Google AI Studio model identifiers only when the configured base URL is Google AI Studio. For Gemini 4 Hydrogen, structured calls SHALL use a reasoning/output-token configuration that leaves budget for visible JSON content.

#### Scenario: Container operation
- **WHEN** an operator follows README configuration and runs Docker Compose
- **THEN** the chat endpoint is reachable and a request can be traced through sanitized structured logs

#### Scenario: Legacy Google AI Studio model
- **WHEN** Google AI Studio is configured with the legacy `gemini-2.5-flash` identifier
- **THEN** the adapter uses the supported `gemini-3.5-flash` identifier without retrying the failed request or changing model names for other providers

#### Scenario: Gemini 4 Hydrogen structured response
- **WHEN** a structured model call is made with Google AI Studio's `gemini-4-hydrogen`
- **THEN** the adapter uses low reasoning and a sufficient completion budget so the provider returns visible JSON rather than an empty content field
