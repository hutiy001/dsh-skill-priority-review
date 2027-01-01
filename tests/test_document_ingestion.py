"""Optional DOCX/PDF parser integration tests."""
from pathlib import Path
import tempfile
import unittest

try:
    from docx import Document
    import fitz
    OPTIONAL_PARSERS = True
except ImportError:
    OPTIONAL_PARSERS = False

from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
