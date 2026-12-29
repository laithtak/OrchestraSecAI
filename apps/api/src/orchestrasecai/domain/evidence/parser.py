"""Bounded extraction of plain text from supported evidence documents."""

import csv
import json
import re
import stat
import subprocess
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject

from orchestrasecai.domain.evidence.language import language_hint

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".json": "application/json",
}
MAX_TEXT = 600_000
MAX_ROWS = 25_000
MAX_PAGES = 250
MAX_ARCHIVE_SIZE = 60 * 1024 * 1024
MAX_ENTRY_SIZE = 8 * 1024 * 1024
MAX_CHUNK = 2_000
MAX_OCR_PAGES = 4
MAX_RENDER_BYTES = 8 * 1024 * 1024
WORD_NAMESPACE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ACTIVE_PDF = {
    "/AA",
    "/AcroForm",
    "/EmbeddedFile",
    "/EmbeddedFiles",
    "/FileAttachment",
    "/GoToR",
    "/ImportData",
    "/JavaScript",
    "/JS",
    "/Launch",
    "/Movie",
    "/OpenAction",
    "/Rendition",
    "/RichMedia",
    "/Sound",
    "/SubmitForm",
    "/URI",
    "/XFA",
    "/3D",
}
CLEAN_NAME = re.compile(r"[^\x00-\x1f\x7f/\\]{1,180}")


class RejectedDocument(ValueError):
    """The artifact does not meet the safe processing policy."""


class OcrUnavailable(RuntimeError):
    """A configured local OCR dependency failed; the artifact can be retried."""


def kind_for_filename(filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower()
    if not CLEAN_NAME.fullmatch(filename) or suffix not in MEDIA_TYPES:
        raise RejectedDocument("Supply a supported filename without directory components")
    return suffix


def verify_signature(kind: str, header: bytes) -> None:
    if kind == ".pdf" and not header.startswith(b"%PDF-"):
        raise RejectedDocument("Invalid PDF signature")
    if kind == ".docx" and not header.startswith(b"PK\x03\x04"):
        raise RejectedDocument("Invalid DOCX signature")
    if kind in {".txt", ".csv", ".json"} and b"\x00" in header:
        raise RejectedDocument("Plain evidence must be UTF-8 text")


def _ocr_pdf_page(path: Path, number: int, language: str) -> str:
    """Render one page and run fixed local OCR commands under the parser limits."""
    if language not in {"eng", "ara", "eng+ara"}:
        raise OcrUnavailable("OCR language configuration is invalid")
    try:
        rendered = subprocess.run(
            [
                "pdftoppm",
                "-f",
                str(number),
                "-l",
                str(number),
                "-singlefile",
                "-scale-to",
                "1600",
                "-png",
                "-q",
                str(path),
            ],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if rendered.returncode or not rendered.stdout or len(rendered.stdout) > MAX_RENDER_BYTES:
            raise OcrUnavailable("PDF rasterization is unavailable")
        recognized = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", language, "--psm", "6"],
            input=rendered.stdout,
            capture_output=True,
            timeout=7,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OcrUnavailable("Local OCR is unavailable") from exc
    if recognized.returncode or len(recognized.stdout) > MAX_TEXT:
        raise OcrUnavailable("Local OCR is unavailable")
    try:
        return recognized.stdout.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise OcrUnavailable("Local OCR returned invalid text") from exc


def _pdf_file(
    path: Path, *, ocr_enabled: bool = False, ocr_language: str = "eng"
) -> Iterator[tuple[int | None, str | None, str, list[str] | None]]:
    with path.open("rb") as stream:
        reader = PdfReader(stream, strict=True)
        if reader.is_encrypted:
            raise RejectedDocument("Encrypted PDF")
        references = set(reader.xref_objStm)
        references.update(identifier for table in reader.xref.values() for identifier in table)
        if len(references) > 30_000 or len(reader.pages) > MAX_PAGES:
            raise RejectedDocument("PDF exceeds object or page limits")

        stack = [reader.trailer]
        visited = set()
        nodes = 0
        while stack:
            item = stack.pop()
            nodes += 1
            if nodes > 150_000:
                raise RejectedDocument("PDF exceeds structure limits")
            if isinstance(item, IndirectObject):
                if (item.idnum, item.generation) not in visited:
                    visited.add((item.idnum, item.generation))
                    stack.append(item.get_object())
            elif isinstance(item, DictionaryObject):
                if ACTIVE_PDF.intersection(item):
                    raise RejectedDocument("PDF contains active content")
                stack.extend(item.values())
            elif isinstance(item, ArrayObject):
                stack.extend(item)
            elif isinstance(item, NameObject) and item in ACTIVE_PDF:
                raise RejectedDocument("PDF contains active content")

        ocr_pages = 0
        for number, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            section = None
            if ocr_enabled and len(text.strip()) < 20:
                ocr_pages += 1
                if ocr_pages > MAX_OCR_PAGES:
                    raise RejectedDocument("PDF exceeds the OCR page limit")
                text = _ocr_pdf_page(path, number, ocr_language)
                section = "OCR page"
            yield number, section, text, None


def _docx_file(path: Path) -> Iterator[tuple[int | None, str | None, str, list[str] | None]]:
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 1_000 or sum(item.file_size for item in entries) > MAX_ARCHIVE_SIZE:
            raise RejectedDocument("DOCX exceeds archive limits")
        names = {item.filename for item in entries}
        if len(names) != len(entries) or "word/document.xml" not in names:
            raise RejectedDocument("Invalid DOCX part inventory")
        for item in entries:
            location = PurePosixPath(item.filename)
            lower = item.filename.lower()
            if (
                location.is_absolute()
                or ".." in location.parts
                or "\\" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)
                or item.flag_bits & 1
                or item.file_size > MAX_ENTRY_SIZE
                or item.file_size > 200 * max(item.compress_size, 1)
                or any(
                    word in lower for word in ("vbaproject", "activex", "embeddings/", "oleobject")
                )
            ):
                raise RejectedDocument("DOCX contains disallowed or oversized archive parts")
            if lower.endswith(".rels"):
                root = fromstring(archive.read(item))
                if any(
                    relation.attrib.get("TargetMode", "").lower() == "external" for relation in root
                ):
                    raise RejectedDocument("DOCX contains an external relationship")

        document = fromstring(archive.read("word/document.xml"))
    for element in document.iter():
        if element.tag in {
            WORD_NAMESPACE + name for name in ("object", "altChunk", "control", "instrText")
        }:
            raise RejectedDocument("DOCX contains embedded or active content")
    body = document.find(WORD_NAMESPACE + "body")
    if body is None:
        raise RejectedDocument("DOCX has no document body")
    paragraph_number = 0
    table_number = 0
    for element in body:
        if element.tag == WORD_NAMESPACE + "p":
            paragraph_number += 1
            text = " ".join(node.text or "" for node in element.iter(WORD_NAMESPACE + "t"))
            yield None, f"paragraph {paragraph_number}", text, None
        elif element.tag == WORD_NAMESPACE + "tbl":
            table_number += 1
            for row_number, row in enumerate(element.findall(WORD_NAMESPACE + "tr"), 1):
                cells = []
                reliable = True
                for cell in row.findall(WORD_NAMESPACE + "tc"):
                    if (
                        cell.find(".//" + WORD_NAMESPACE + "gridSpan") is not None
                        or cell.find(".//" + WORD_NAMESPACE + "vMerge") is not None
                        or cell.find(WORD_NAMESPACE + "tbl") is not None
                    ):
                        reliable = False
                    paragraphs = cell.iter(WORD_NAMESPACE + "p")
                    cells.append(
                        "\n".join(
                            " ".join(
                                node.text or "" for node in paragraph.iter(WORD_NAMESPACE + "t")
                            )
                            for paragraph in paragraphs
                        )
                    )
                if not cells:
                    continue
                text = " | ".join(cells)
                yield (
                    None,
                    f"table {table_number} row {row_number}",
                    text,
                    cells if reliable else None,
                )


def _text_file(
    path: Path, kind: str
) -> Iterator[tuple[int | None, str | None, str, list[str] | None]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        if kind == ".json":
            raw = source.read(MAX_TEXT + 1)
            if len(raw) > MAX_TEXT:
                raise RejectedDocument("JSON exceeds text limit")
            json.loads(raw)
            yield None, "JSON", raw, None
        elif kind == ".csv":
            for number, row in enumerate(csv.reader(source, strict=True), 1):
                if number > MAX_ROWS or len(row) > 200:
                    raise RejectedDocument("CSV exceeds row or column limits")
                yield None, f"row {number}", " | ".join(row), row
        else:
            raw = source.read(MAX_TEXT + 1)
            if len(raw) > MAX_TEXT:
                raise RejectedDocument("Text exceeds extraction limit")
            yield None, None, raw, None


def extract(
    path: Path, kind: str, *, ocr_enabled: bool = False, ocr_language: str = "eng"
) -> list[dict]:
    if kind == ".pdf":
        pages = _pdf_file(path, ocr_enabled=ocr_enabled, ocr_language=ocr_language)
    elif kind == ".docx":
        pages = _docx_file(path)
    else:
        pages = _text_file(path, kind)
    chunks = []
    total = 0
    for page, section, text, cells in pages:
        total += len(text)
        if total > MAX_TEXT or "\x00" in text:
            raise RejectedDocument("Document exceeds text constraints")
        if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in text):
            raise RejectedDocument("Document contains invalid text characters")
        text = text.strip()
        for offset in range(0, len(text), MAX_CHUNK):
            part = text[offset : offset + MAX_CHUNK]
            language, confidence = language_hint(part)
            chunks.append(
                {
                    "page": page,
                    "section": section,
                    "text": part,
                    "language": language,
                    "language_confidence": confidence,
                    "table_cells": cells if cells is not None and len(text) <= MAX_CHUNK else None,
                }
            )
        if len(chunks) > 3_000:
            raise RejectedDocument("Document exceeds chunk limit")
    if not chunks:
        raise RejectedDocument("Document has no extractable text")
    return chunks
