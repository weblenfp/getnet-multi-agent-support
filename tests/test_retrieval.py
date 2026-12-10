from pathlib import Path
import socket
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
