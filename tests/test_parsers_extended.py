"""
Testes Unitários para Formatos Expandidos (.dotm, .dot, .doc, .docx, .docm, .rtf, .dotx, .odt),
Conversão de Arquivos, Cache de Embeddings e Progresso de Ingestão.
"""

import tempfile
import unittest
import zipfile
from pathlib import Path

from parsers.parser_factory import DocumentParserFactory
from parsers.docx_parser import DocxDocumentParser
from parsers.odt_parser import ODTDocumentParser
from parsers.doc_parser import DocDocumentParser
from core.converter import DocumentConverter
from core.embedder import LocalEmbedder
from server import UploadJobManager

class TestParsersExtended(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_factory_supports_all_8_formats(self):
        exts = [".docx", ".docm", ".dotx", ".dotm", ".odt", ".doc", ".dot", ".rtf"]
        for ext in exts:
            self.assertIn(ext, DocumentParserFactory._parsers)

    def test_odt_parser(self):
        odt_file = self.temp_path / "test_normativo.odt"
        content_xml = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
  <office:body>
    <office:text>
      <text:h>Normativo Habitacional MN_HAB_005</text:h>
      <text:p>Regra de enquadramento do programa habitacional em 2026.</text:p>
    </office:text>
  </office:body>
</office:document-content>"""
        with zipfile.ZipFile(odt_file, "w") as z:
            z.writestr("content.xml", content_xml)

        parsed = DocumentParserFactory.parse_file(odt_file)
        self.assertEqual(parsed["code"], "MN_HAB_005")
        self.assertGreater(parsed["total_pages"], 0)
        self.assertIn("enquadramento", parsed["pages"][0]["text"].lower())

    def test_docx_variants(self):
        for ext in [".docx", ".docm", ".dotx", ".dotm"]:
            doc_file = self.temp_path / f"MO_100{ext}"
            doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>Manual de Operacoes MO_100</w:t></w:r></w:p>
    <w:p><w:r><w:t>Conteudo normativo de operacoes bancarias.</w:t></w:r></w:p>
  </w:body>
</w:document>"""
            with zipfile.ZipFile(doc_file, "w") as z:
                z.writestr("word/document.xml", doc_xml)

            parsed = DocumentParserFactory.parse_file(doc_file)
            self.assertEqual(parsed["code"], "MO_100")
            self.assertGreater(len(parsed["pages"]), 0)

    def test_doc_legacy_parser(self):
        doc_file = self.temp_path / "legado.doc"
        # Cria arquivo binário contendo trechos legíveis UTF-16 / ASCII
        text = "Normativo Consignado CO_999\nRegras de consignado."
        binary_content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + text.encode("utf-16-le")
        doc_file.write_bytes(binary_content)

        parsed = DocumentParserFactory.parse_file(doc_file)
        self.assertIn("CO_999", parsed["code"])

    def test_document_converter(self):
        title = "Normativo Teste"
        content = "Linha 1 do normativo.\nLinha 2 do normativo."
        pages = [{"page_number": 1, "section_title": "Regras Geral", "text": content}]

        for fmt in ["pdf", "docx", "txt", "rtf", "odt", "html"]:
            output_bytes = DocumentConverter.convert_text_to_format(
                title=title, content=content, target_format=fmt, pages=pages, code="MN_001", friendly_name="Normativo"
            )
            self.assertIsInstance(output_bytes, bytes)
            self.assertGreater(len(output_bytes), 10)

    def test_embedder_token_cache_performance(self):
        embedder = LocalEmbedder()
        text = "Normativo habitacional de credito imobiliario com regras de alçada " * 20
        # Deve executar repetidas vezes sem lentidão
        emb1 = embedder.embed_text(text)
        emb2 = embedder.embed_text(text)
        self.assertEqual(emb1, emb2)
        self.assertGreater(len(embedder._token_cache), 0)

    def test_upload_job_manager(self):
        job_id = UploadJobManager.create_job()
        self.assertIsNotNone(job_id)
        job = UploadJobManager.get_job(job_id)
        self.assertEqual(job["status"], "processing")

        UploadJobManager.update_job(job_id, 50, "Processando vetores...")
        job = UploadJobManager.get_job(job_id)
        self.assertEqual(job["percent"], 50)

        UploadJobManager.complete_job(job_id, {"status": "ok"})
        job = UploadJobManager.get_job(job_id)
        self.assertEqual(job["status"], "completed")
        self.assertEqual(job["percent"], 100)

        job_id_2 = UploadJobManager.create_job()
        UploadJobManager.cancel_job(job_id_2)
        self.assertTrue(UploadJobManager.is_cancelled(job_id_2))
        job_cancel = UploadJobManager.get_job(job_id_2)
        self.assertEqual(job_cancel["status"], "cancelled")

if __name__ == "__main__":
    unittest.main()
