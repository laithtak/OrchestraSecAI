"""DOCX rows retain cells only when the structure is unambiguous."""

from zipfile import ZipFile

from orchestrasecai.domain.evidence.parser import extract


def _document(tmp_path, row):
    path = tmp_path / "evidence.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body><w:p><w:r><w:t>Introduction</w:t></w:r></w:p>'
        f'<w:tbl><w:tr>{row}</w:tr></w:tbl></w:body></w:document>'
    )
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return path


def test_docx_table_cells_and_source_rows(tmp_path):
    row = (
        '<w:tc><w:p><w:r><w:t>AC-1</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Owner | reviewer</w:t></w:r></w:p></w:tc>'
    )
    chunks = extract(_document(tmp_path, row), ".docx")
    assert [(item["section"], item["table_cells"]) for item in chunks] == [
        ("paragraph 1", None),
        ("table 1 row 1", ["AC-1", "Owner | reviewer"]),
    ]


def test_merged_docx_cells_do_not_claim_table_structure(tmp_path):
    row = (
        '<w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr>'
        '<w:p><w:r><w:t>Merged</w:t></w:r></w:p></w:tc>'
    )
    chunks = extract(_document(tmp_path, row), ".docx")
    assert chunks[1]["text"] == "Merged"
    assert chunks[1]["table_cells"] is None


def test_split_docx_row_keeps_text_without_partial_cells(tmp_path):
    row = f'<w:tc><w:p><w:r><w:t>{"A" * 2100}</w:t></w:r></w:p></w:tc>'
    chunks = extract(_document(tmp_path, row), ".docx")
    assert len(chunks) == 3
    assert all(item["section"] == "table 1 row 1" for item in chunks[1:])
    assert all(item["table_cells"] is None for item in chunks[1:])
