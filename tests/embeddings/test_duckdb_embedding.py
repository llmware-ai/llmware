""" Short test for the DuckDB vector db - uses a fake model, so no model download or server is needed. """

import importlib.util

import numpy as np
import pytest

from llmware.library import Library
from llmware.embeddings import EmbeddingHandler
from llmware.configs import DuckDBConfig


class _FakeModel:

    # one-hot style vectors, so the nearest block to a query is known in advance
    model_name = "fake-onehot"
    embedding_dims = 4
    keywords = ["salary", "vacation", "contract", "benefits"]

    def embedding(self, sentences):
        return np.array([[1.0 if k in s.lower() else 0.0 for k in self.keywords] for s in sentences],
                        dtype=np.float32)


@pytest.mark.skipif(importlib.util.find_spec("duckdb") is None, reason="duckdb is not installed")
def test_duckdb_embedding_and_query(tmp_path):

    DuckDBConfig().set_config("db_path", str(tmp_path / "test_vectors.duckdb"))

    folder = tmp_path / "docs"
    folder.mkdir()
    for name, text in [("a.txt", "Salary is paid monthly."), ("b.txt", "Vacation is twenty days."),
                       ("c.txt", "The contract ends with notice."), ("d.txt", "Benefits include dental.")]:
        (folder / name).write_text(text)

    library = Library().create_new_library("test_embedding_duckdb")
    library.add_files(str(folder))

    model = _FakeModel()
    handler = EmbeddingHandler(library)

    summary = handler.create_new_embedding("duckdb", model)
    assert summary["embeddings_created"] == 4

    results = handler.search_index(model.embedding(["vacation"])[0], "duckdb", model, sample_count=2)
    assert len(results) == 2
    assert "Vacation" in results[0][0]["text_search"]
    assert results[0][1] < results[1][1]

    handler.delete_index("duckdb", model.model_name, model.embedding_dims)
    library.delete_library(confirm_delete=True)
