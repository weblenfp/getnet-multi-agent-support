import json
from pydantic import BaseModel
from app.config import Settings
from app.contracts import ProcessingUnavailable


class OpenAIModel:
    """OpenAI-compatible chat boundary. No tools or customer identity are delegated to the model."""
    def __init__(self, settings: Settings):
        from openai import OpenAI
        self.settings = settings
        self.client = OpenAI(api_key=settings.api_key or 'unconfigured', base_url=settings.base_url,
                             timeout=settings.model_timeout, max_retries=0)

    def _call(self, instruction, payload, schema=None):
        if not self.settings.api_key:
            raise ProcessingUnavailable('Model provider is not configured')
        if schema:
            instruction += '\nReturn only a JSON object matching this schema: ' + json.dumps(schema.model_json_schema())
        try:
            response = self.client.chat.completions.create(
                model=self.settings.model,
                messages=[{'role': 'system', 'content': instruction},
                          {'role': 'user', 'content': json.dumps(payload, ensure_ascii=False, default=str)}],
                **({'response_format': {'type': 'json_object'}} if schema else {}),
                max_completion_tokens=1200,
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
