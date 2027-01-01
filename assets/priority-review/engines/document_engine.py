"""Local document ingestion with hashes and page/paragraph provenance."""
from __future__ import annotations

import hashlib
from pathlib import Path
import zipfile
from typing import Any, Dict, List


SUPPORTED = {".txt", ".md", ".docx", ".pdf"}
MAX_BYTES = 50 * 1024 * 1024
MAX_UNCOMPRESSED_DOCX_BYTES = 200 * 1024 * 1024
MAX_DOCX_MEMBERS = 2000
MAX_PDF_PAGES = 5000
MAX_EXTRACTED_CHARS = 20_000_000


class DocumentError(ValueError):
    pass


def parse_document(file_path: str) -> Dict[str, Any]:
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise DocumentError("document does not exist or is not a regular file")
    if path.suffix.lower() not in SUPPORTED:
        raise DocumentError(f"unsupported document type: {path.suffix}")
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise DocumentError("document exceeds 50 MiB ingestion limit")
    raw = path.read_bytes()
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    suffix = path.suffix.lower()
    pages: List[Dict[str, Any]] = []
    warnings: List[str] = []
    if suffix in (".txt", ".md"):
        text = raw.decode("utf-8", errors="replace")
        pages = [{"page": 1, "text": text}]
    elif suffix == ".docx":
        try:
            with zipfile.ZipFile(path) as archive:
                members = archive.infolist()
                if len(members) > MAX_DOCX_MEMBERS:
                    raise DocumentError("DOCX contains too many archive members")
                if sum(item.file_size for item in members) > MAX_UNCOMPRESSED_DOCX_BYTES:
                    raise DocumentError("DOCX uncompressed content exceeds safety limit")
        except zipfile.BadZipFile as exc:
            raise DocumentError("invalid DOCX archive") from exc
        try:
            from docx import Document
        except ImportError as exc:
            raise DocumentError("DOCX parser unavailable; install optional python-docx dependency") from exc
        document = Document(str(path))
        paragraphs = [{"paragraph": i + 1, "text": p.text}
                      for i, p in enumerate(document.paragraphs) if p.text.strip()]
        tables = []
        for ti, table in enumerate(document.tables, 1):
            for ri, row in enumerate(table.rows, 1):
                tables.append({"table": ti, "row": ri, "cells": [cell.text for cell in row.cells]})
        # Tables often contain claim charts, parameter lists and applicant
        # metadata. Keep them in extracted text as well as structured locators;
        # omitting them would silently discard material relevant to review.
        table_text = [
            "\\t".join(cell for cell in row["cells"] if cell)
            for row in tables
        ]
        text = "\\n".join(
            part for part in
            ["\\n".join(item["text"] for item in paragraphs),
             "\\n".join(table_text)]
            if part
        )
        pages = [{"page": None, "paragraphs": paragraphs, "tables": tables}]
    else:
        try:
            import fitz
        except ImportError as exc:
            raise DocumentError("PDF parser unavailable; install optional PyMuPDF dependency") from exc
        pages = []
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            if pdf.page_count > MAX_PDF_PAGES:
                raise DocumentError("PDF exceeds 5000-page ingestion limit")
            for index, page in enumerate(pdf, 1):
                pages.append({"page": index, "text": page.get_text("text")})
        text = "\n".join(item["text"] for item in pages)
        if not text.strip():
            warnings.append("PDF contains no extractable text; OCR is not performed by this adapter.")
    if len(text) > MAX_EXTRACTED_CHARS:
        raise DocumentError("extracted document text exceeds 20 million character limit")
    return {"document_id": digest.split(":", 1)[1][:16], "file_name": path.name,
            "media_type": suffix[1:], "size_bytes": size, "source_hash": digest,
            "text": text, "pages": pages, "warnings": warnings,
            "parser": "document_engine", "parser_version": "2.0.0-alpha.1"}
