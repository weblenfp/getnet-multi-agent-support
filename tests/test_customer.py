import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from app.customer import CustomerRepository


@pytest.fixture
def repository():
    return CustomerRepository(Path('data/customers.json'))


def test_three_tools_are_grounded_and_read_only(repository):
    tools = repository.for_user('cliente1988')
    schedule = tools.get_settlement_schedule()
    assert schedule.available
    assert schedule.data['settlement_schedule'][0]['deposit_date'] == '2026-12-11'
    assert tools.get_terminal_diagnostics().data['terminal_diagnostics']['connectivity'] == 'wifi_unstable'
    assert tools.get_recent_transactions().data['recent_transactions'][-1]['decline_reason'] == 'issuer_declined'
    schedule.data['settlement_schedule'].clear()
    assert tools.get_settlement_schedule().data['settlement_schedule']


def test_missing_and_other_customers(repository, tmp_path):
    tools = repository.for_user('missing')
    assert not tools.get_settlement_schedule().available
    assert tools.get_recent_transactions().data == {}
    with pytest.raises(TypeError):
        tools.get_settlement_schedule('cliente1988')
    path = tmp_path / 'customers.json'
    path.write_text(json.dumps({'empty': {'account_status': 'active'}}))
    assert not CustomerRepository(path).for_user('empty').get_terminal_diagnostics().available


def test_distinct_records_do_not_mix(tmp_path):
    raw = json.loads(Path('data/customers.json').read_text())
    raw['other'] = {'account_status': 'blocked', 'recent_transactions': []}
    path = tmp_path / 'customers.json'
    path.write_text(json.dumps(raw))
    repo = CustomerRepository(path)
    assert repo.for_user('other').get_recent_transactions().data['account_status'] == 'blocked'
    assert repo.for_user('cliente1988').get_recent_transactions().data['account_status'] == 'active'


def test_invalid_fixture_fails_validation(tmp_path):
    path = tmp_path / 'bad.json'
    path.write_text('{"a":{"account_status":"unknown"}}')
    with pytest.raises(ValidationError):
        CustomerRepository(path)
