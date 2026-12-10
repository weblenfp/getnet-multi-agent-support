# customer-support Specification

## Purpose

Resolve customer-specific settlement and terminal issues using scoped local records, with clear escalation for problems requiring human intervention.

## Requirements

### Requirement: Scoped read-only customer tools
Customer assistance SHALL use three read-only tools backed by `data/customers.json`: `get_settlement_schedule`, `get_terminal_diagnostics`, and `get_recent_transactions`. Each SHALL restrict results to the request's `user_id`; `cliente1988` SHALL have representative demo records. Missing users or fields SHALL yield explicit unavailable results without exposing other records.

#### Scenario: Customer isolation
- **WHEN** a request names another customer in its message or supplies an unknown identifier
- **THEN** tools use only the submitted `user_id` and never fall back to `cliente1988` or reveal another customer's records

### Requirement: Grounded settlement assistance
Settlement answers SHALL use the customer's schedule and recent transactions, distinguish pending from paid amounts, and interpret relative sales dates using the request clock in `America/Sao_Paulo`. They SHALL NOT invent payment dates or guarantees.

#### Scenario: C03 yesterday's sales
- **WHEN** `cliente1988` asks "When will the money from yesterday's sales be deposited?"
- **THEN** SUPPORT calls settlement and transaction tools, selects yesterday's sales, and explains the recorded deposit schedule in English

### Requirement: Grounded terminal assistance
Terminal and decline assistance SHALL use customer diagnostics, and decline questions SHALL also consult recent transactions. Recoverable connectivity issues SHALL receive supported troubleshooting; hardware faults and account blocks SHALL trigger handoff. The service SHALL NOT claim to modify accounts, terminals, or transactions.

#### Scenario: C05 connectivity issue
- **WHEN** `cliente1988` asks "My card machine won't connect to the internet, what should I do?"
- **THEN** SUPPORT checks diagnostics and provides supported connectivity steps or requires handoff if a hardware fault is recorded

#### Scenario: C08 transaction decline
- **WHEN** `cliente1988` asks "My card machine is showing a transaction decline error."
- **THEN** SUPPORT checks diagnostics and recent transactions, explains the recorded reason without inventing issuer details, and requires handoff if an account block is recorded

#### Scenario: Missing customer evidence
- **WHEN** the requested customer data is absent or tools fail
- **THEN** the answer explains the limitation in the input language and requires handoff rather than inventing customer information
