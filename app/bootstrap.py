from app.config import Settings
from app.model import OpenAIModel
from app.retrieval import LocalEmbeddings, KnowledgeIndex
from app.search import DuckDuckGoSearch
from app.customer import CustomerRepository
from app.knowledge import KnowledgeAgent
from app.support import CustomerSupportAgent
from app.orchestration import Orchestrator
from app.observability import configure_trace_logger


def build_service(settings: Settings | None = None):
    configure_trace_logger()
    settings = settings or Settings.from_env()
    model = OpenAIModel(settings)
    embeddings = LocalEmbeddings(settings.embedding_model, settings.embedding_cache, settings.embedding_offline)
    index = KnowledgeIndex(settings.chroma_path, embeddings)
    index.ingest(settings.data_dir / 'knowledge_base')
    search = DuckDuckGoSearch(settings.search_timeout)
    return Orchestrator(model, KnowledgeAgent(model, index, search),
                        CustomerSupportAgent(model, CustomerRepository(settings.data_dir / 'customers.json')))
