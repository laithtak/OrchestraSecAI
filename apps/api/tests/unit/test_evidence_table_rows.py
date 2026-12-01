"""CSV cell structure remains exact when a complete row fits one chunk."""

from orchestrasecai.domain.evidence.parser import extract


def test_quoted_csv_cells_and_row_provenance(tmp_path):
    source = tmp_path / "inventory.csv"
    source.write_text('control,evidence,note\nAC-1,"owner, reviewer","contains | pipe"\n')
    chunks = extract(source, ".csv")
    assert [(row["section"], row["table_cells"]) for row in chunks] == [
        ("row 1", ["control", "evidence", "note"]),
        ("row 2", ["AC-1", "owner, reviewer", "contains | pipe"]),
    ]
    assert chunks[1]["page"] is None


def test_oversized_row_does_not_claim_partial_table_structure(tmp_path):
    source = tmp_path / "wide.csv"
    source.write_text("A," + "B" * 2100 + "\n")
    chunks = extract(source, ".csv")
    assert len(chunks) == 2
    assert all(chunk["section"] == "row 1" and chunk["table_cells"] is None for chunk in chunks)
