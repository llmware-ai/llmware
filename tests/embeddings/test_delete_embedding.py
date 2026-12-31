"""Embedding deletion should leave the library ready for another install."""

from unittest.mock import Mock, patch

import pytest

from llmware.configs import ChromaDBConfig, LLMWareConfig, SQLiteConfig
from llmware.library import Library
from llmware.models import ModelCatalog
from llmware.resources import CollectionWriter


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setitem(LLMWareConfig._base_fp, "home_path", str(tmp_path))
    monkeypatch.setitem(LLMWareConfig._conf, "collection_db", "sqlite")
    monkeypatch.setitem(SQLiteConfig._conf, "sqlite_db_folder_path", str(tmp_path))
    return Library().create_new_library("embedding_test")


def test_delete_resets_status_only_after_last_embedding(library):
    initial = library.get_embedding_status()
    library.update_embedding_status("yes", "model", "chromadb", embedded_blocks=1)
    first = library.get_embedding_status()
    library.update_embedding_status("yes", "model", "faiss", embedded_blocks=2)

    library.update_embedding_status("delete", "model", "faiss")
    assert library.get_embedding_status() == first

    # Repeating a deletion must not append a record with status "delete".
    library.update_embedding_status("delete", "model", "faiss")
    assert library.get_embedding_status() == first

    library.update_embedding_status("delete", "model", "chromadb")
    assert library.get_embedding_status() == initial

    library.update_embedding_status("yes", "model", "chromadb", embedded_blocks=1)
    assert library.get_embedding_status() == first


def test_reinstall_indexes_the_same_blocks(library, tmp_path, monkeypatch):
    pytest.importorskip("chromadb")
    monkeypatch.setitem(ChromaDBConfig._conf, "host", None)
    monkeypatch.setitem(ChromaDBConfig._conf, "persistent_path", str(tmp_path / "chroma"))
    CollectionWriter(library.library_name).write_new_record(
        {"text_search": "A short note", "doc_ID": 1, "block_ID": 1, "embedding_flags": ""}
    )

    # Use local ChromaDB and SQLite without downloading an embedding model.
    model = Mock(model_name="test-model", embedding_dims=2)
    model.embedding.return_value = [[1.0, 0.0]]
    with patch.object(ModelCatalog, "load_model", return_value=model):
        first = library.install_new_embedding("test-model", "chromadb")
        assert first["embeddings_created"] == 1
        library.delete_installed_embedding("test-model", "chromadb")
        second = library.install_new_embedding("test-model", "chromadb")
        assert second["embeddings_created"] == 1
