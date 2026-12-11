from pathlib import Path
import socket
from io import BytesIO
from urllib.error import HTTPError
from app.retrieval import KnowledgeIndex
from tests.helpers import HashEmbeddings


def write_doc(directory, text):
    directory.mkdir(exist_ok=True)
    (directory / 'test.md').write_text('---\ntitle: Crediário\nsource_url: https://example.org/crediario\ncurated_at: 2026-12-10\n---\n'+text)


def test_update_delete_and_restart(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError('Unexpected network access')
    monkeypatch.setattr(socket, 'create_connection', no_network)
    docs = tmp_path / 'docs'
    write_doc(docs, 'Crediário offers up to 48 installments depending on issuer.')
    index = KnowledgeIndex(tmp_path / 'db', HashEmbeddings())
    assert index.ingest(docs) == 1
    first = index.collection.get()['ids']
    assert index.ingest(docs) == 1
    assert index.collection.get()['ids'] == first
    evidence = index.retrieve('Crediário installments issuer')
    assert evidence and '48' in evidence[0].text
    assert evidence[0].source.url == 'https://example.org/crediario'
    restarted = KnowledgeIndex(tmp_path / 'db', HashEmbeddings())
    assert restarted.retrieve('Crediário installments')
    write_doc(docs, 'Crediário now supports 24 installments depending on issuer.')
    index.ingest(docs)
    assert index.collection.count() == 1
    assert first[0] not in index.collection.get()['ids']
    assert '24' in index.retrieve('Crediário installments')[0].text
    (docs / 'test.md').unlink()
    assert index.ingest(docs) == 0
    assert index.retrieve('Crediário installments') == []


def test_embedding_identity_separates_indexes(tmp_path):
    first = HashEmbeddings()
    second = HashEmbeddings()
    second.identity = 'another-model'
    assert KnowledgeIndex(tmp_path, first).collection.name != KnowledgeIndex(tmp_path, second).collection.name


def test_actual_corpus_has_sources(tmp_path):
    index = KnowledgeIndex(tmp_path, HashEmbeddings())
    assert index.ingest(Path('data/knowledge_base')) == 6
    assert any('48' in e.text for e in index.retrieve('crediário installments card issuer'))


def test_fetch_urls_extracts_html_and_falls_back_on_waf(tmp_path, monkeypatch):
    docs = tmp_path / 'docs'
    write_doc(docs, 'Curated fallback text.')

    class HtmlResponse(BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): self.close()

    calls = 0

    def fake_urlopen(request, timeout):
        nonlocal calls
        calls += 1
        if calls == 1:
            return HtmlResponse(b'<html><head><title>Ignore</title></head><body><h1>Live title</h1>'
                                b'<p>Live content.</p><script>secret()</script></body></html>')
        raise HTTPError(request.full_url, 403, 'WAF', {}, None)

    monkeypatch.setattr('app.retrieval.urlopen', fake_urlopen)
    index = KnowledgeIndex(tmp_path / 'db', HashEmbeddings())
    assert index.ingest(docs, fetch_urls=True) == 1
    evidence = index.retrieve('Live content')
    assert evidence and 'Live title' in evidence[0].text
    assert 'secret' not in evidence[0].text

    write_doc(docs, 'Curated fallback text.')
    index = KnowledgeIndex(tmp_path / 'db-fallback', HashEmbeddings())
    assert index.ingest(docs, fetch_urls=True) == 1
    evidence = index.retrieve('Curated fallback')
    assert evidence and evidence[0].text == 'Curated fallback text.'
    assert evidence[0].source.url == 'https://example.org/crediario'


def test_fetch_urls_replaces_existing_markdown_chunk(tmp_path, monkeypatch):
    docs = tmp_path / 'docs'
    write_doc(docs, 'Local Markdown content.')
    index = KnowledgeIndex(tmp_path / 'db', HashEmbeddings())
    assert index.ingest(docs) == 1
    local = index.collection.get(include=['documents'])
    local_id = local['ids'][0]
    assert local['documents'] == ['Local Markdown content.']

    class HtmlResponse(BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): self.close()

    def fake_urlopen(request, timeout):
        return HtmlResponse(b'<html><body><h1>Live HTML content.</h1></body></html>')

    monkeypatch.setattr('app.retrieval.urlopen', fake_urlopen)
    assert index.ingest(docs, fetch_urls=True) == 1

    live = index.collection.get(include=['documents'])
    assert live['documents'] == ['Live HTML content.']
    assert live['ids'][0] != local_id
