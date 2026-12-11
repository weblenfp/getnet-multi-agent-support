import json
import logging
import pytest
from fastapi.testclient import TestClient
from app.api import create_app
from app.contracts import ChatResponse, ProcessingUnavailable


class Stub:
    calls = 0
    def chat(self, request, request_id):
        self.calls += 1
        return ChatResponse(request_id=request_id, answer="Your request was received.", language="en", route="KNOWLEDGE")


@pytest.fixture
def service():
    return Stub()


def test_contract(service):
    with TestClient(create_app(service)) as client:
        r = client.post('/chat', json={"message": "What is Getnet?", "user_id": "cliente1988"})
    assert r.status_code == 200
    assert set(r.json()) == {'request_id', 'answer', 'language', 'route', 'sources', 'handoff'}
    assert r.headers['X-Request-ID'] == r.json()['request_id']


@pytest.mark.parametrize('body', [{}, {'message': ' '}, {'message': 123, 'user_id': 'x'},
    {'message': 'What is Getnet?', 'user_id': ''}, {'message': 'O que é Getnet?', 'user_id': None}])
def test_invalid(service, body):
    with TestClient(create_app(service)) as client:
        r = client.post('/chat', json=body)
    assert r.status_code == 422
    assert r.json()['error']['code'] == 'invalid'
    assert service.calls == 0
    assert 'input' not in r.text


def test_unavailable(service):
    def fail(*args):
        raise ProcessingUnavailable()
    service.chat = fail
    with TestClient(create_app(service)) as client:
        for message, language in [('What is Getnet?', 'en'), ('Como funciona a Getnet?', 'pt')]:
            r = client.post('/chat', json={'message': message, 'user_id': 'cliente1988'})
            assert r.status_code == 503
            assert r.json()['language'] == language


def test_metrics_reflect_requests_without_pii(service):
    with TestClient(create_app(service)) as client:
        first = client.post('/chat', json={'message': 'What is Getnet?', 'user_id': 'cliente1988'})
        second = client.get('/metrics')
        metrics = second.json()
    assert first.status_code == 200
    assert second.status_code == 200
    assert metrics['total_requests'] == 1
    assert metrics['routes'] == {'KNOWLEDGE': 1}
    assert metrics['handoffs'] == 0
    assert metrics['handoff_rate'] == 0.0
    assert metrics['errors'] == {}
    assert metrics['latency_ms']['average'] >= 0
    assert metrics['latency_ms']['p95'] >= 0
    assert 'cliente1988' not in second.text and 'What is Getnet?' not in second.text


def test_infrastructure_probes_are_excluded_from_metrics_and_trace(service, caplog):
    caplog.set_level(logging.INFO, logger='getnet.trace')
    caplog.clear()
    with TestClient(create_app(service)) as client:
        health = client.get('/health')
        metrics = client.get('/metrics')

    assert health.status_code == 200
    assert metrics.status_code == 200
    assert health.headers['X-Request-ID']
    assert metrics.headers['X-Request-ID']
    assert metrics.json()['total_requests'] == 0
    events = [json.loads(record.message) for record in caplog.records
              if record.name == 'getnet.trace']
    assert not any(event.get('route') == 'UNKNOWN' for event in events)


def test_dashboard_is_offline_html_and_excluded_from_metrics(service):
    with TestClient(create_app(service)) as client:
        dashboard = client.get('/dashboard')
        metrics = client.get('/metrics')

    assert dashboard.status_code == 200
    assert dashboard.headers['content-type'].startswith('text/html')
    assert 'setInterval(refresh, 3000)' in dashboard.text
    assert metrics.json()['total_requests'] == 0
