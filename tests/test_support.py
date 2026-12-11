import json
from datetime import datetime, timezone
from pathlib import Path
import pytest
from app.customer import CustomerRepository
from app.support import CustomerSupportAgent, SupportPlan

NOW = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
CASES = [
 ("When will the money from yesterday's sales be deposited?", 'settlement', ['get_settlement_schedule', 'get_recent_transactions']),
 ("My card machine won't connect to the internet, what should I do?", 'connectivity', ['get_terminal_diagnostics']),
 ("My card machine is showing a transaction decline error.", 'decline', ['get_terminal_diagnostics', 'get_recent_transactions']),
]


class Model:
    def __init__(self, intent): self.intent = intent
    def structured(self, instruction, payload, schema):
        return SupportPlan(intents=[self.intent])


@pytest.mark.parametrize('message,intent,calls', CASES)
def test_support_scenarios(message, intent, calls):
    agent = CustomerSupportAgent(Model(intent), CustomerRepository(Path('data/customers.json')))
    result = agent.run(message, 'cliente1988', NOW)
    assert [r.tool for r in result.results] == calls
    assert result.escalation is None
    if intent == 'settlement':
        schedule = result.results[0].data['settlement_schedule']
        assert len(schedule) == 1 and schedule[0]['sale_date'] == '2026-12-09'
        assert schedule[0]['deposit_date'] == '2026-12-11' and schedule[0]['status'] == 'pending'
    if intent == 'decline':
        assert result.results[1].data['recent_transactions'][-1]['decline_reason'] == 'issuer_declined'


@pytest.mark.parametrize('variant,expected', [('hardware', 'hardware'), ('account', 'account'), ('missing', 'insufficient')])
def test_escalation_variants(tmp_path, variant, expected):
    raw = json.loads(Path('data/customers.json').read_text())
    if variant == 'hardware': raw['cliente1988']['terminal_diagnostics']['hardware_fault'] = True
    if variant == 'account': raw['cliente1988']['account_status'] = 'blocked'
    if variant == 'missing': del raw['cliente1988']['terminal_diagnostics']
    path = tmp_path / 'customers.json'; path.write_text(json.dumps(raw))
    result = CustomerSupportAgent(Model('connectivity'), CustomerRepository(path)).run('network issue', 'cliente1988', NOW)
    assert result.escalation == expected


def test_unknown_and_no_yesterday():
    agent = CustomerSupportAgent(Model('settlement'), CustomerRepository(Path('data/customers.json')))
    assert agent.run('my sales', 'unknown', NOW).escalation == 'insufficient'


def test_future_clock_rebases_yesterday_settlement_and_transactions():
    agent = CustomerSupportAgent(Model('settlement'), CustomerRepository(Path('data/customers.json')))
    future = datetime(2027, 1, 9, 12, tzinfo=timezone.utc)
    result = agent.run("yesterday's sales", 'cliente1988', future)
    schedule = result.results[0].data['settlement_schedule']
    transactions = result.results[1].data['recent_transactions']
    assert result.escalation is None
    assert len(schedule) == 1
    assert schedule[0]['sale_date'] == '2027-01-08'
    assert schedule[0]['deposit_date'] == '2027-01-10'
    assert all(t['sale_date'] == '2027-01-08' for t in transactions)


def test_current_demo_date_has_yesterday_settlement():
    agent = CustomerSupportAgent(Model('settlement'), CustomerRepository(Path('data/customers.json')))
    result = agent.run("yesterday's sales", 'cliente1988', datetime(2026, 12, 11, 12, tzinfo=timezone.utc))
    schedule = result.results[0].data['settlement_schedule']
    assert result.escalation is None
    assert len(schedule) == 1
    assert schedule[0]['sale_date'] == '2026-12-10'
    assert schedule[0]['deposit_date'] == '2026-12-12'
