"""Scanned PDF fallback is opt-in, bounded, and leaves active-content checks intact."""

from subprocess import CompletedProcess

import pytest
from pypdf import PdfWriter

from orchestrasecai.domain.evidence import parser, storage
from orchestrasecai.domain.evidence.parser import RejectedDocument, extract


def _blank_pdf(path, pages=1):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=300, height=300)
    with path.open("wb") as stream:
        writer.write(stream)


def test_scanned_page_requires_opt_in_and_keeps_page_reference(tmp_path, monkeypatch):
    source = tmp_path / "scan.pdf"
    _blank_pdf(source)
    with pytest.raises(RejectedDocument, match="no extractable text"):
        extract(source, ".pdf")
    calls = []

    def fake_ocr(_path, page, language):
        calls.append((page, language))
        return "The access review is completed by the security team."

    monkeypatch.setattr(parser, "_ocr_pdf_page", fake_ocr)
    chunks = extract(source, ".pdf", ocr_enabled=True, ocr_language="eng")
    assert calls == [(1, "eng")]
    assert chunks[0]["page"] == 1
    assert chunks[0]["section"] == "OCR page"
    assert chunks[0]["language"] == "en"


def test_ocr_page_budget_rejects_long_scanned_pdf(tmp_path, monkeypatch):
    source = tmp_path / "scan.pdf"
    _blank_pdf(source, pages=5)
    calls = []
    monkeypatch.setattr(
        parser, "_ocr_pdf_page", lambda _path, page, _lang: calls.append(page) or "text"
    )
    with pytest.raises(RejectedDocument, match="OCR page limit"):
        extract(source, ".pdf", ocr_enabled=True)
    assert calls == [1, 2, 3, 4]


def test_missing_ocr_dependency_is_retryable(monkeypatch):
    monkeypatch.setattr(storage.get_settings(), "grc_artifact_ocr_enabled", True)
    monkeypatch.setattr(
        storage.subprocess,
        "run",
        lambda *_args, **_kwargs: CompletedProcess(args=[], returncode=3, stdout=b""),
    )
    with pytest.raises(storage.StorageUnavailable, match="local OCR"):
        storage.parse_document(b"%PDF-synthetic", ".pdf")


def test_ocr_language_argument_is_fixed(tmp_path):
    with pytest.raises(parser.OcrUnavailable, match="configuration"):
        parser._ocr_pdf_page(tmp_path / "scan.pdf", 1, "eng;curl")
