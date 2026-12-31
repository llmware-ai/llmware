import pytest

from llmware.parsers import TextParser


def test_csv_keeps_final_partial_batch(tmp_path):
    (tmp_path / "rows.csv").write_text('a,1\nb,2\n"c,d",3\n', encoding="utf-8")

    batches = TextParser().csv_file_handler(tmp_path, "rows.csv", batch_size=2)

    assert batches == [[["a", "1"], ["b", "2"]], [["c,d", "3"]]]


@pytest.mark.parametrize(
    "batch_size, expected",
    [
        (1, ["a|1\n", "b|2\n", "c|3\n"]),
        (2, ["a|1\nb|2\n", "c|3\n"]),
        (3, ["a|1\nb|2\nc|3\n"]),
        (4, ["a|1\nb|2\nc|3\n"]),
    ],
)
def test_tsv_text_batches(tmp_path, batch_size, expected):
    (tmp_path / "rows.tsv").write_text("a\t1\nb\t2\nc\t3\n", encoding="utf-8")

    batches = TextParser().csv_file_handler(
        tmp_path, "rows.tsv", batch_size=batch_size, interpret_as_table=False, separator="|"
    )

    assert batches == expected


def test_empty_csv_has_no_batches(tmp_path):
    (tmp_path / "empty.csv").touch()

    assert TextParser().csv_file_handler(tmp_path, "empty.csv") == []
