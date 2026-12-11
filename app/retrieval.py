"""Curated corpus ingestion and persistent vector retrieval."""
import argparse
import hashlib
from html.parser import HTMLParser
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import chromadb
from chromadb.config import Settings as ChromaSettings
import yaml
from app.contracts import Embeddings, Evidence, Source


class LocalEmbeddings:
    def __init__(self, model: str, cache: Path, offline: bool = True):
        import os
        os.environ.setdefault('HF_HOME', str(cache.resolve() / 'huggingface'))
        os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
        from fastembed import TextEmbedding
        self.identity = f"fastembed:{model}:v1"
        self.model = TextEmbedding(model_name=model, cache_dir=str(cache),
                                   local_files_only=offline, threads=2)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts)]


class _TextExtractor(HTMLParser):
    """Extract readable text while ignoring document chrome and executable content."""

    _ignored = {'head', 'script', 'style', 'template', 'nav', 'footer', 'aside'}
    _breaks = {'br', 'p', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article'}

    def __init__(self):
        super().__init__()
        self._ignored_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self._ignored:
            self._ignored_depth += 1
        elif tag in self._breaks and not self._ignored_depth:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self._ignored and self._ignored_depth:
            self._ignored_depth -= 1
        elif tag in self._breaks and not self._ignored_depth:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self._ignored_depth:
            self.parts.append(data)

    def text(self) -> str:
        lines = (' '.join(line.split()) for line in ''.join(self.parts).splitlines())
        return '\n'.join(line for line in lines if line).strip()


def fetch_url_text(source_url: str, timeout: float = 8.0) -> str | None:
    """Fetch and extract readable HTML, returning None for expected live-site failures."""
    request = Request(source_url, headers={'User-Agent': 'getnet-support-corpus/1.0'})
    try:
        with urlopen(request, timeout=timeout) as response:
            parser = _TextExtractor()
            parser.feed(response.read().decode('utf-8', errors='replace'))
            text = parser.text()
            return text or None
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError):
        return None


class KnowledgeIndex:
    def __init__(self, path: Path, embeddings: Embeddings):
        self.embeddings = embeddings
        self.client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False))
        identity = hashlib.sha256(embeddings.identity.encode()).hexdigest()[:16]
        self.collection = self.client.get_or_create_collection(
            name=f"getnet-{identity}", embedding_function=None,
            metadata={"hnsw:space": "cosine", "embedding_identity": embeddings.identity})

    def ingest(self, directory: Path, fetch_urls: bool = False, fetch_timeout: float = 8.0) -> int:
        docs, metadata, ids = [], [], []
        for path in sorted(directory.glob('*.md')):
            raw = path.read_text(encoding='utf-8')
            parts = raw.split('---', 2)
            if len(parts) != 3 or parts[0].strip():
                raise ValueError(f"Missing frontmatter: {path.name}")
            meta = yaml.safe_load(parts[1])
            for field in ('source_url', 'title', 'curated_at'):
                if not meta.get(field):
                    raise ValueError(f"Missing {field}: {path.name}")
            if not str(meta['source_url']).startswith('https://'):
                raise ValueError('Curated sources must be HTTPS URLs')
            body = parts[2].strip()
            if fetch_urls:
                body = fetch_url_text(str(meta['source_url']), timeout=fetch_timeout) or body
            # Paragraph-aware bounded chunks preserve context for short curated articles.
            paragraphs = re.split(r'\n\s*\n', body)
            chunks, current = [], ''
            for paragraph in paragraphs:
                if len(current) + len(paragraph) > 1400 and current:
                    chunks.append(current)
                    current = current[-150:] + '\n'
                current += paragraph + '\n\n'
            if current.strip():
                chunks.append(current.strip())
            for number, text in enumerate(chunks):
                digest = hashlib.sha256(f'{path.name}:{number}:{text}'.encode()).hexdigest()
                ids.append(digest)
                docs.append(text)
                metadata.append({"url": str(meta['source_url']), "title": str(meta['title']),
                                 "curated_at": str(meta['curated_at']), "file": path.name})
        existing = set(self.collection.get(include=[])['ids'])
        # Write new data before removing superseded chunks so a failed embedding keeps the old index.
        new = [i for i, key in enumerate(ids) if key not in existing]
        if new:
            self.collection.upsert(ids=[ids[i] for i in new], documents=[docs[i] for i in new],
                metadatas=[metadata[i] for i in new],
                embeddings=self.embeddings.embed([docs[i] for i in new]))
        stale = existing - set(ids)
        if stale:
            self.collection.delete(ids=sorted(stale))
        return len(ids)

    def retrieve(self, query: str) -> list[Evidence]:
        count = self.collection.count()
        if not count:
            return []
        result = self.collection.query(query_embeddings=self.embeddings.embed([query]),
            n_results=min(3, count), include=['documents', 'metadatas', 'distances'])
        return [Evidence(text=text, source=Source(url=meta['url'], title=meta['title']))
            for text, meta, distance in zip(result['documents'][0], result['metadatas'][0], result['distances'][0])
            if distance <= .80]


def main():
    parser = argparse.ArgumentParser(description='Ingest the curated Getnet knowledge base.')
    parser.add_argument('--fetch-urls', action='store_true',
                        help='attempt live HTML ingestion and fall back to curated Markdown')
    args = parser.parse_args()
    from app.config import Settings
    settings = Settings.from_env()
    embeddings = LocalEmbeddings(settings.embedding_model, settings.embedding_cache, settings.embedding_offline)
    index = KnowledgeIndex(settings.chroma_path, embeddings)
    print(f"Indexed {index.ingest(settings.data_dir / 'knowledge_base', fetch_urls=args.fetch_urls)} chunks")


if __name__ == '__main__':
    main()
