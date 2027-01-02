"""Optional DOCX/PDF parser integration tests."""
from pathlib import Path
import tempfile
import unittest

try:
    from docx import Document
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    OPTIONAL_PARSERS = True
except ImportError:
    OPTIONAL_PARSERS = False

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets/priority-review"))
from engines.document_engine import parse_document, DocumentError


@unittest.skipUnless(OPTIONAL_PARSERS, "install requirements-documents.txt")
class DocumentIngestionTests(unittest.TestCase):
    def test_docx_text_and_table_extraction(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.docx"
            doc = Document()
            doc.add_paragraph("Patent description sample")
            table = doc.add_table(rows=1, cols=1)
            table.cell(0, 0).text = "Claim 1"
            doc.save(path)
            result = parse_document(str(path))
            self.assertIn("Patent description sample", result["text"])
            self.assertIn("Claim 1", result["pages"][0]["tables"][0]["cells"][0])
            self.assertTrue(result["source_hash"].startswith("sha256:"))
            self.assertIn("\n", result["text"])
            self.assertNotIn("\\n", result["text"])
            self.assertNotIn("\\t", result["text"])

    def test_docx_table_cells_use_real_tabs_and_separate_lines(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "表格与空格 路径.docx"
            doc = Document()
            doc.add_paragraph("说明书正文")
            table = doc.add_table(rows=1, cols=2)
            table.cell(0, 0).text = "参数A"
            table.cell(0, 1).text = "0.5-2.0mm"
            doc.save(path)
            result = parse_document(str(path))
            self.assertIn("参数A\t0.5-2.0mm", result["text"])
            self.assertTrue(result["text"].startswith("说明书正文\n"))
            self.assertEqual(result["file_name"], "表格与空格 路径.docx")

    def test_txt_bom_is_stripped(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "中文 路径.txt"
            path.write_bytes("\ufeff第一行\n第二行".encode("utf-8"))
            result = parse_document(str(path))
            self.assertEqual(result["text"], "第一行\n第二行")
            self.assertEqual(result["file_name"], "中文 路径.txt")

    def test_corrupt_docx_fails_safely_without_leaking_content(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "corrupt.docx"
            path.write_bytes(b"PK\x03\x04not-a-real-docx")
            with self.assertRaises(DocumentError) as ctx:
                parse_document(str(path))
            self.assertNotIn("confidential", str(ctx.exception))

    def test_pdf_page_text_and_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.pdf"
            pdf = fitz.open()
            page = pdf.new_page()
            page.insert_text((72, 72), "Patent PDF sample")
            pdf.save(path)
            pdf.close()
            result = parse_document(str(path))
            self.assertEqual(len(result["pages"]), 1)
            self.assertIn("Patent PDF sample", result["text"])
            self.assertTrue(result["source_hash"].startswith("sha256:"))

    def test_unsupported_document_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.exe"
            path.write_text("not a document", encoding="utf-8")
            with self.assertRaises(DocumentError):
                parse_document(str(path))

    def test_scanned_pdf_reports_ocr_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "扫描件.pdf"
            pdf = fitz.open()
            pdf.new_page()
            pdf.save(path)
            pdf.close()
            result = parse_document(str(path))
            self.assertEqual(result["text"].strip(), "")
            self.assertTrue(any("OCR is not performed" in w for w in result["warnings"]))

    def test_corrupt_pdf_fails_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "corrupt.pdf"
            path.write_bytes(b"%PDF-1.7\ntruncated")
            with self.assertRaises(DocumentError):
                parse_document(str(path))


if __name__ == "__main__":
    unittest.main()
