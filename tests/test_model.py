from types import SimpleNamespace
import pytest
from app.model import OpenAIModel, compatible_model_name, provider_request_options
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


def test_google_ai_studio_legacy_model_is_normalized_only_for_google():
    google = 'https://generativelanguage.googleapis.com/v1beta/openai/'
    assert compatible_model_name(google, 'gemini-2.5-flash') == 'gemini-3.5-flash'
    assert compatible_model_name(google, 'gemini-2.5-flash-lite') == 'gemini-2.5-flash-lite'
    assert compatible_model_name('https://api.groq.com/openai/v1', 'gemini-2.5-flash') == 'gemini-2.5-flash'


def test_google_hydrogen_uses_budget_for_thinking_and_structured_output():
    google = 'https://generativelanguage.googleapis.com/v1beta/openai/'
    assert provider_request_options(google, 'gemini-4-hydrogen', SafetyDecision) == {
        'response_format': {'type': 'json_object'},
        'max_completion_tokens': 2400,
        'reasoning_effort': 'low',
    }
    assert provider_request_options('https://api.groq.com/openai/v1', 'llama-3.3-70b', SafetyDecision) == {
        'response_format': {'type': 'json_object'},
        'max_completion_tokens': 1200,
    }


def test_google_hydrogen_request_uses_low_reasoning_options():
    model = OpenAIModel(Settings(
        api_key='test-key',
        base_url='https://generativelanguage.googleapis.com/v1beta/openai/',
        model='gemini-4-hydrogen',
    ))
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        from types import SimpleNamespace
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content='{"allowed":true}')
        )])

    model.client.chat.completions.create = create
    assert model.structured('policy', {'message': 'weather'}, SafetyDecision).allowed
    assert captured['model'] == 'gemini-4-hydrogen'
    assert captured['reasoning_effort'] == 'low'
    assert captured['max_completion_tokens'] == 2400
