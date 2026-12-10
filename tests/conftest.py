from datetime import datetime, timezone
from pathlib import Path
import pytest
from app.customer import CustomerRepository
from app.knowledge import KnowledgeAgent
from app.support import CustomerSupportAgent
from app.retrieval import KnowledgeIndex
from app.orchestration import Orchestrator
from tests.helpers import HashEmbeddings, ScenarioModel


class FakeSearch:
    def __init__(self): self.calls = []
    def search(self, query):
        self.calls.append(query)
        if 'weather' in query:
            text = 'Porto Alegre Brazil forecast for 2026-12-11: rain and temperatures from 18 to 23 C.'
        else:
            text = 'EUR/BRL quote at 2026-12-10T09:00:00-03:00: 1 EUR equals 6.20 BRL.'
        return [{'href': 'https://example.org/current', 'title': 'Current evidence', 'body': text}]


@pytest.fixture
def components(tmp_path):
    model = ScenarioModel()
    index = KnowledgeIndex(tmp_path / 'chroma', HashEmbeddings())
    index.ingest(Path('data/knowledge_base'))
    search = FakeSearch()
    knowledge = KnowledgeAgent(model, index, search)
    support = CustomerSupportAgent(model, CustomerRepository(Path('data/customers.json')))
    service = Orchestrator(model, knowledge, support,
        clock=lambda: datetime(2026, 12, 10, 12, tzinfo=timezone.utc))
    return service, model, knowledge, support, search
