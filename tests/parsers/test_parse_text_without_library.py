import copy

import pytest

from llmware.configs import LLMWareConfig
from llmware.parsers import Parser

TEXT = "The quick brown fox jumps over the lazy dog. " * 40


@pytest.fixture
def parser(tmp_path, monkeypatch):
    monkeypatch.setattr(LLMWareConfig, "_base_fp", copy.deepcopy(LLMWareConfig._base_fp))
    LLMWareConfig.set_home(str(tmp_path))
    return Parser()


@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "notes.txt").write_text(TEXT, encoding="utf-8")
    return folder


def test_parse_text_matches_parse_one_text(parser, folder):
    blocks = parser.parse_text(str(folder), write_to_db=False)

    assert len(blocks) > 1
    assert "".join(block["text"] for block in blocks) == TEXT
    one_file = parser.parse_one_text(str(folder), "notes.txt")
    assert [block["text"] for block in blocks] == [block["text"] for block in one_file]


def test_parse_text_uses_requested_chunk_size(parser, folder):
    blocks = parser.parse_text(str(folder), write_to_db=False, text_chunk_size=400)

    assert len(blocks) > 1
    assert max(len(block["text"]) for block in blocks[:-1]) <= 400


def test_ingest_to_json_reads_text_files(parser, folder):
    result = parser.ingest_to_json(str(folder))

    assert result["processed_files"] == ["notes.txt"]
    assert result["rejected_files"] == []
