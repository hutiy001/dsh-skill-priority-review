"""Local document ingestion with hashes and page/paragraph provenance."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict, List


SUPPORTED = {".txt", ".md", ".docx", ".pdf"}
MAX_BYTES = 50 * 1024 * 1024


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
        text = "\n".join(item["text"] for item in paragraphs)
        pages = [{"page": None, "paragraphs": paragraphs, "tables": tables}]
    else:
        try:
            import fitz
        except ImportError as exc:
            raise DocumentError("PDF parser unavailable; install optional PyMuPDF dependency") from exc
        pages = []
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            for index, page in enumerate(pdf, 1):
                pages.append({"page": index, "text": page.get_text("text")})
        text = "\n".join(item["text"] for item in pages)
        if not text.strip():
            warnings.append("PDF contains no extractable text; OCR is not performed by this adapter.")
    return {"document_id": digest.split(":", 1)[1][:16], "file_name": path.name,
            "media_type": suffix[1:], "size_bytes": size, "source_hash": digest,
            "text": text, "pages": pages, "warnings": warnings,
            "parser": "document_engine", "parser_version": "2.0.0-alpha.1"}
