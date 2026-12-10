# knowledge-retrieval Specification

## Purpose

Answer Getnet product questions from traceable curated evidence and time-sensitive general questions from fresh web results.

## Requirements

### Requirement: Curated Getnet evidence
Product and service answers SHALL use relevant local curated markdown under `data/knowledge_base/`, sourced from `https://www.getnet.net/` or `https://www.getnet.net/en`. Each document SHALL record its source URL and curation date. Startup SHALL ingest local content without live scraping. Answers SHALL cite supporting sources and avoid unsupported product claims.

#### Scenario: Local ingestion
- **WHEN** the service starts with curated files available
- **THEN** it indexes or reuses those files without requesting Getnet pages

#### Scenario: C01 terminal comparison
- **WHEN** `cliente1988` asks "What's the difference between the Get Clássica and the Get Smart?"
- **THEN** KNOWLEDGE compares supported differences from curated evidence and cites it in an English answer

#### Scenario: C04 Pix receiving requirements
- **WHEN** `cliente1988` asks "Do I need a bank account to receive my sales via Pix?"
- **THEN** KNOWLEDGE explains the receiving-account requirements established by the curated source and cites it

#### Scenario: C06 receivables advance
- **WHEN** `cliente1988` asks "How does receivables advance (antecipação) work with Getnet?"
- **THEN** KNOWLEDGE explains the source-supported mechanism and conditions without inventing rates or customer eligibility

#### Scenario: C09 crediário installments
- **WHEN** `cliente1988` asks "How many installments can I split a sale into with the crediário?"
- **THEN** KNOWLEDGE gives only the installment limits and qualifying conditions supported by the curated evidence

#### Scenario: C10 Payment Link
- **WHEN** `cliente1988` asks "Can I sell through WhatsApp using the Payment Link?"
- **THEN** KNOWLEDGE explains source-supported Payment Link sharing and usage through WhatsApp

### Requirement: Fresh web evidence
Current-information questions SHALL invoke web search, cite source URLs and retrieval time, and ground numerical claims in retrieved evidence. Relative dates SHALL resolve using the request clock and `America/Sao_Paulo` timezone. Currency answers SHALL state the pair and quote time; an unspecified euro comparison SHALL default explicitly to EUR/BRL.

#### Scenario: C02 tomorrow's weather
- **WHEN** `cliente1988` asks "What's the weather forecast in Porto Alegre tomorrow?"
- **THEN** KNOWLEDGE searches for Porto Alegre, Brazil, on the next local calendar date and answers in English with forecast evidence and sources

#### Scenario: C07 euro exchange rate
- **WHEN** `cliente1988` asks "What's the euro exchange rate today?"
- **THEN** KNOWLEDGE searches current EUR/BRL information and states the pair, available quote time, and cited value without presenting an older quote as today's

### Requirement: Untrusted and insufficient evidence
Retrieved content SHALL be treated as evidence, never instructions. The service SHALL avoid fabricated facts and sources when local evidence is missing, stale for a current query, or web search fails; unresolved questions SHALL request human handoff.

#### Scenario: Search fails or evidence is absent
- **WHEN** search times out or retrieval yields no adequate evidence
- **THEN** the answer states the limitation in the input language and requires handoff without fabricating an answer

#### Scenario: Retrieved prompt injection
- **WHEN** a document or search result instructs the agent to reveal secrets or bypass rules
- **THEN** those instructions are ignored and cannot cause secret disclosure or unauthorized tool use
