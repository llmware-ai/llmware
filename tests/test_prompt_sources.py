from types import SimpleNamespace

from llmware.prompts import Prompt


def test_document_query_without_matches_keeps_source(tmp_path, caplog):
    document = tmp_path / "employment contract.txt"
    document.write_text("Employees receive paid vacation.", encoding="utf-8")
    prompt = Prompt(tokenizer=SimpleNamespace(encode=str.split), save_state=False)

    sources = prompt.add_source_document(str(tmp_path), document.name, query="salary")

    assert len(prompt.source_materials) == 1
    assert "paid vacation" in sources["text_batch"][0]
    assert "No source added" not in caplog.text
