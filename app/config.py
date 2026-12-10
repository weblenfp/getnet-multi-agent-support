from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path("data")
    chroma_path: Path = Path(".chroma")
    embedding_cache: Path = Path(".cache/embeddings")
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_offline: bool = True
    model: str = "gpt-4.1-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    search_timeout: float = 8
    model_timeout: float = 25

    @classmethod
    def from_env(cls):
        return cls(
            data_dir=Path(os.getenv("DATA_DIR", "data")),
            chroma_path=Path(os.getenv("CHROMA_PATH", ".chroma")),
            embedding_cache=Path(os.getenv("EMBEDDING_CACHE", ".cache/embeddings")),
            embedding_model=os.getenv("EMBEDDING_MODEL", cls.embedding_model),
            embedding_offline=os.getenv("EMBEDDING_OFFLINE", "true").lower() == "true",
            model=os.getenv("OPENAI_MODEL", cls.model),
            base_url=os.getenv("OPENAI_BASE_URL", cls.base_url),
            api_key=os.getenv("OPENAI_API_KEY", ""),
            search_timeout=float(os.getenv("SEARCH_TIMEOUT", "8")),
            model_timeout=float(os.getenv("MODEL_TIMEOUT", "25")),
        )
