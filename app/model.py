import json
from pydantic import BaseModel
from app.config import Settings
from app.contracts import ProcessingUnavailable


def compatible_model_name(base_url: str, model: str) -> str:
    """Keep legacy Google AI Studio model configuration usable.

    Google can continue listing retired model IDs while rejecting them from
    the OpenAI-compatible chat endpoint with 404. Do not apply this mapping
    to other OpenAI-compatible providers, where the configured model is part
    of the provider contract.
    """
    if 'generativelanguage.googleapis.com/v1beta/openai' in base_url.rstrip('/'):
        return {
            'gemini-2.5-flash': 'gemini-3.5-flash',
        }.get(model, model)
    return model


def provider_request_options(base_url: str, model: str, schema: type[BaseModel] | None) -> dict:
    options = {
        'max_completion_tokens': 1200,
    }
    if schema:
        options['response_format'] = {'type': 'json_object'}
    # Hydrogen defaults to high reasoning. Its thought tokens share the
    # completion budget, so short structured calls can consume the whole
    # 1200-token budget before emitting JSON. Low reasoning is appropriate for
    # this application's routing, extraction, and grounded-answer calls.
    if ('generativelanguage.googleapis.com/v1beta/openai' in base_url.rstrip('/')
            and model == 'gemini-4-hydrogen'):
        options['reasoning_effort'] = 'low'
        options['max_completion_tokens'] = 2400
    return options


class OpenAIModel:
    """OpenAI-compatible chat boundary. No tools or customer identity are delegated to the model."""
    def __init__(self, settings: Settings):
        from openai import OpenAI
        self.settings = settings
        self.model = compatible_model_name(settings.base_url, settings.model)
        self.client = OpenAI(api_key=settings.api_key or 'unconfigured', base_url=settings.base_url,
                             timeout=settings.model_timeout, max_retries=0)

    def _call(self, instruction, payload, schema=None):
        if not self.settings.api_key:
            raise ProcessingUnavailable('Model provider is not configured')
        if schema:
            instruction += '\nReturn only a JSON object matching this schema: ' + json.dumps(schema.model_json_schema())
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{'role': 'system', 'content': instruction},
                          {'role': 'user', 'content': json.dumps(payload, ensure_ascii=False, default=str)}],
                **provider_request_options(self.settings.base_url, self.model, schema),
            )
            text = response.choices[0].message.content
            if not text:
                raise ValueError('Empty response')
            return schema.model_validate_json(text) if schema else text.strip()
        except Exception as exc:
            raise ProcessingUnavailable('Model processing failed') from exc

    def structured(self, instruction: str, payload: dict, schema: type[BaseModel]):
        return self._call(instruction, payload, schema)

    def generate(self, instruction: str, payload: dict) -> str:
        return self._call(instruction, payload)
