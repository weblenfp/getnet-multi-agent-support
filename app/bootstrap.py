import logging
import sys
from app.config import Settings
from app.model import OpenAIModel
from app.retrieval import LocalEmbeddings, KnowledgeIndex
from app.search import DuckDuckGoSearch
from app.customer import CustomerRepository
from app.knowledge import KnowledgeAgent
from app.support import CustomerSupportAgent
from app.orchestration import Orchestrator


def build_service(settings: Settings | None = None):
    trace = logging.getLogger('getnet.trace')
    trace.setLevel(logging.INFO)
    if not trace.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter('%(message)s'))
        trace.addHandler(handler)
    trace.propagate = False
    settings = settings or Settings.from_env()
    model = OpenAIModel(settings)
    embeddings = LocalEmbeddings(settings.embedding_model, settings.embedding_cache, settings.embedding_offline)
    index = KnowledgeIndex(settings.chroma_path, embeddings)
    index.ingest(settings.data_dir / 'knowledge_base')
    search = DuckDuckGoSearch(settings.search_timeout)
    return Orchestrator(model, KnowledgeAgent(model, index, search),
                        CustomerSupportAgent(model, CustomerRepository(settings.data_dir / 'customers.json')))
