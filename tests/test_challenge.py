from concurrent.futures import ThreadPoolExecutor
import json
import logging
import pytest
from fastapi.testclient import TestClient
from app.api import create_app
from app.language import detect_language

CASES = [
 ('C01', "What's the difference between the Get Clássica and the Get Smart?", 'KNOWLEDGE', [], 'business-management'),
 ('C02', "What's the weather forecast in Porto Alegre tomorrow?", 'KNOWLEDGE', [], '2026-12-11'),
 ('C03', "When will the money from yesterday's sales be deposited?", 'SUPPORT', ['get_settlement_schedule', 'get_recent_transactions'], '2026-12-11'),
 ('C04', "Do I need a bank account to receive my sales via Pix?", 'KNOWLEDGE', [], 'receiving account'),
 ('C05', "My card machine won't connect to the internet, what should I do?", 'SUPPORT', ['get_terminal_diagnostics'], 'Wi-Fi'),
 ('C06', "How does receivables advance (antecipação) work with Getnet?", 'KNOWLEDGE', [], 'advance fee'),
 ('C07', "What's the euro exchange rate today?", 'KNOWLEDGE', [], 'EUR/BRL'),
 ('C08', "My card machine is showing a transaction decline error.", 'SUPPORT', ['get_terminal_diagnostics', 'get_recent_transactions'], 'issuer_declined'),
 ('C09', "How many installments can I split a sale into with the crediário?", 'KNOWLEDGE', [], '48'),
 ('C10', "Can I sell through WhatsApp using the Payment Link?", 'KNOWLEDGE', [], 'share'),
]


@pytest.mark.parametrize('case,message,route,tools,claim', CASES, ids=[c[0] for c in CASES])
def test_all_ten_api_scenarios(components, caplog, case, message, route, tools, claim):
    service, _, _, _, search = components
    caplog.set_level(logging.INFO, logger='getnet.trace')
    with TestClient(create_app(service)) as client:
        response = client.post('/chat', json={'message': message, 'user_id': 'cliente1988'})
    assert response.status_code == 200
    body = response.json()
    assert body['route'] == route and body['language'] == 'en'
    assert detect_language(body['answer']) == 'en'
    assert claim in body['answer'] and not body['handoff']['required']
    assert bool(body['sources']) == (route == 'KNOWLEDGE')
    events = [json.loads(r.message) for r in caplog.records if r.name == 'getnet.trace']
    calls = [e['tool'] for e in events if 'tool' in e]
    assert calls == tools
    if case == 'C02':
        assert 'Porto Alegre Brazil' in search.calls[0] and '2026-12-11' in search.calls[0]
        assert body['sources'][0]['retrieved_at']
    elif case == 'C07':
        assert 'EUR/BRL' in search.calls[0] and '2026-12-10' in search.calls[0]
        assert '2026-12-10T09:00:00-03:00' in body['answer']
    else:
        assert not search.calls
    assert message not in caplog.text and 'cliente1988' not in caplog.text
    assert all(e['request_id'] == body['request_id'] for e in events)
    assert any(e['node'] == 'GuardrailNode' for e in events)
    assert any(e['node'] == 'RouterNode' for e in events)


def test_concurrent_customer_isolation_and_hybrid(components, caplog):
    service = components[0]
    caplog.set_level(logging.INFO, logger='getnet.trace')
    with TestClient(create_app(service)) as client:
        def post(user):
            return client.post('/chat', json={'message': "When will the money from yesterday's sales be deposited?", 'user_id': user}).json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            bodies = list(pool.map(post, ['cliente1988', 'unknown', 'cliente1988', 'unknown']))
        hybrid = client.post('/chat', json={'message': 'How does advance work and when will my settlement be deposited?', 'user_id': 'cliente1988'}).json()
    assert len({b['request_id'] for b in bodies}) == 4
    for user, body in zip(['cliente1988', 'unknown', 'cliente1988', 'unknown'], bodies):
        assert body['handoff']['required'] == (user == 'unknown')
        assert ('1250.00' in body['answer']) == (user == 'cliente1988')
    assert hybrid['route'] == 'HYBRID' and hybrid['sources']
    assert '1250.00' in hybrid['answer'] and 'advance fee' in hybrid['answer']
    for private in ['cliente1988', '1250.00', 'DEMO-POS-1988', 'issuer_declined']:
        assert private not in caplog.text


def test_model_failure_is_localized_503(components):
    from app.contracts import ProcessingUnavailable
    service, model, _, _, _ = components
    def unavailable(*args): raise ProcessingUnavailable()
    model.structured = unavailable
    with TestClient(create_app(service)) as client:
        for message, language in [('How does Getnet work?', 'en'), ('Como funciona a Getnet?', 'pt'),
                                   ('Wie funktioniert die Zahlungsabwicklung bei Getnet?', 'de')]:
            result = client.post('/chat', json={'message': message, 'user_id': 'cliente1988'})
            assert result.status_code == 503
            assert result.json()['language'] == language
            assert detect_language(result.json()['error']['message']) == language
