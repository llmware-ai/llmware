from types import SimpleNamespace

from llmware.util import Sources


def test_source_larger_than_context_window_is_split_into_batches():
    words = [f"w{i}" for i in range(25)]
    client = SimpleNamespace(
        source_materials=[],
        context_window_size=10,
        tokenizer=SimpleNamespace(encode=str.split, decode=" ".join),
    )

    Sources(client).package_source([{"text": " ".join(words), "file_source": "report.txt", "page_num": 1}])

    batches = [batch["text"].split() for batch in client.source_materials]
    assert batches == [words[:10], words[10:20], words[20:]]
