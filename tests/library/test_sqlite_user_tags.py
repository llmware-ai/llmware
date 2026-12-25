"""Regression tests for list-valued user_tags in SQLite parsing records."""

import json
import sqlite3
from contextlib import closing
from io import BytesIO

import pytest

from llmware.configs import LLMWareConfig, SQLiteConfig
from llmware.library import Library
from llmware.resources import SQLiteWriter


@pytest.mark.parametrize("tags", [[], ["science", "中文", "O'Brien"], "existing tag"])
def test_sqlite_parsing_record_user_tags(tmp_path, monkeypatch, tags):
    db = tmp_path / "blocks.db"
    monkeypatch.setattr(LLMWareConfig, "get_llmware_path", lambda: str(tmp_path))
    monkeypatch.setattr(SQLiteConfig, "get_uri_string", lambda: str(db))

    writer = SQLiteWriter("blocks")
    writer.create_table("blocks", writer.schema)
    record = dict.fromkeys(writer.schema, "")
    record.update(text="example", table="", user_tags=tags)
    SQLiteWriter("blocks").write_new_parsing_record(record)

    with closing(sqlite3.connect(db)) as conn:
        (stored,) = conn.execute("SELECT user_tags FROM blocks").fetchone()
    assert record["user_tags"] == tags
    if isinstance(tags, list):
        assert json.loads(stored) == tags
    else:
        assert stored == tags


def test_add_website_with_sqlite(tmp_path, monkeypatch):
    pytest.importorskip("bs4")
    pytest.importorskip("lxml")
    db = tmp_path / "library.db"
    monkeypatch.setitem(LLMWareConfig._base_fp, "home_path", str(tmp_path))
    monkeypatch.setitem(LLMWareConfig._conf, "collection_db", "sqlite")
    monkeypatch.setattr(SQLiteConfig, "get_uri_string", lambda: str(db))
    html = b"<p class='story'>This offline article is long enough to be indexed as a website text block.</p>"
    monkeypatch.setattr("urllib.request.urlopen", lambda request: BytesIO(html))

    library = Library().create_new_library(library_name="web_import")
    library.add_website("https://news.example.com/article", get_links=False)

    with closing(sqlite3.connect(db)) as conn:
        text, tags = conn.execute("SELECT text_block, user_tags FROM web_import").fetchone()
    assert "offline article" in text
    assert json.loads(tags) == []
