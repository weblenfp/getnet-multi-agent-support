from types import SimpleNamespace
import pytest
from app.model import OpenAIModel
from app.config import Settings
from app.contracts import ProcessingUnavailable
from app.orchestration import SafetyDecision


def test_model_adapter_validates_structured_output_and_roles():
    model = OpenAIModel(Settings(api_key='test-key'))
    captured = {}
    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"allowed":true}'))])
    model.client.chat.completions.create = create
    decision = model.structured('Policy instructions', {'message': 'untrusted user text'}, SafetyDecision)
    assert decision.allowed
    assert captured['messages'][0]['role'] == 'system'
    assert captured['messages'][1]['role'] == 'user'
    assert 'untrusted user text' not in captured['messages'][0]['content']
    assert captured['response_format'] == {'type': 'json_object'}
    def malformed(**kwargs):
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='not valid JSON'))])
    model.client.chat.completions.create = malformed
    with pytest.raises(ProcessingUnavailable): model.structured('policy', {}, SafetyDecision)


def test_model_without_configuration_fails_cleanly():
    with pytest.raises(ProcessingUnavailable):
        OpenAIModel(Settings()).generate('policy', {'message': 'hello'})
