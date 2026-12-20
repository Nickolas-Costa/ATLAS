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
from parsers.base import InvalidDocumentError
from server import UploadJobManager

FIXTURES = Path(__file__).parent / "fixtures"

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

    EXPECTED_WORD_TEXT = (
        "MANUAL NORMATIVO MO 99999 - Habitação\n"
        "1. Diretrizes de comprovação de renda e análise de crédito.\n"
        "Documento | Situação\n"
        "Certidão de matrícula | Obrigatório\n"
        "Consulte o portal interno para detalhes."
    )

    def _full_text(self, path):
        return "\n".join(p["text"] for p in DocumentParserFactory.parse_file(path)["pages"])

    def test_doc_word97_real_file(self):
        # Gerado pelo Word (97-2003): acentos, tabela e hyperlink (campo) devem sair legíveis.
        self.assertEqual(self._full_text(FIXTURES / "word97_sample.doc"), self.EXPECTED_WORD_TEXT)

    def test_dot_extension_uses_same_word97_reader(self):
        dot = self.temp_path / "modelo.dot"
        dot.write_bytes((FIXTURES / "word97_sample.doc").read_bytes())
        self.assertEqual(self._full_text(dot), self.EXPECTED_WORD_TEXT)

    def test_rtf_from_word_ignores_nested_tables(self):
        self.assertEqual(self._full_text(FIXTURES / "word_sample.rtf"), self.EXPECTED_WORD_TEXT)

    def test_doc_that_is_really_rtf_or_html(self):
        fake_rtf = self.temp_path / "intranet.doc"
        fake_rtf.write_bytes((FIXTURES / "word_sample.rtf").read_bytes())
        self.assertEqual(self._full_text(fake_rtf), self.EXPECTED_WORD_TEXT)
        fake_html = self.temp_path / "pagina.doc"
        fake_html.write_bytes("<html><body><p>Regra de crédito CO_999</p></body></html>".encode("utf-8"))
        self.assertIn("Regra de crédito CO_999", self._full_text(fake_html))

    def test_doc_garbage_is_rejected_not_indexed(self):
        bogus = self.temp_path / "lixo.doc"
        bogus.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + "texto".encode("utf-16-le"))
        with self.assertRaises(InvalidDocumentError):
            DocumentParserFactory.parse_file(bogus)

    def test_zip_package_with_doc_junk_and_broken_member(self):
        package = self.temp_path / "MO99999.zip"
        with zipfile.ZipFile(package, "w") as z:
            z.write(FIXTURES / "word97_sample.doc", "MO99999_principal.doc")
            z.write(FIXTURES / "word_sample.rtf", "anexos/Anexo_I.rtf")
            z.writestr("anexos/quebrado.docx", b"nao e zip")
            z.writestr("__MACOSX/._MO99999_principal.doc", b"x")
            z.writestr("~$rascunho.doc", b"x")
            z.writestr("planilha.xls", b"x")
        parsed = DocumentParserFactory.parse_file(package)
        inventory = parsed["pages"][0]["text"]
        self.assertIn("MO99999_principal.doc", inventory)
        self.assertIn("Anexo_I.rtf", inventory)
        self.assertIn("quebrado.docx (", inventory)
        self.assertIn("planilha.xls (formato não suportado)", inventory)
        self.assertNotIn("rascunho", inventory)
        self.assertNotIn("MACOSX", inventory)
        self.assertIn("[MO99999_principal]", parsed["pages"][1]["section_title"])

    def test_zip_main_manual_comes_before_annexes(self):
        from parsers.zip_parser import ZipPackageParser
        names = ["MO43000_Anexo_II_Formulario.doc", "MO43000_tabela.xlsx", "MO43000_orientacoes.pdf", "MO43000.doc"]
        ordered = sorted(names, key=lambda n: ZipPackageParser._package_order_key(n, "MO43000"))
        self.assertEqual(ordered[0], "MO43000.doc")           # mesmo nome do pacote
        self.assertEqual(ordered[1], "MO43000_orientacoes.pdf")  # texto comum antes de anexos
        self.assertEqual(set(ordered[2:]), {"MO43000_Anexo_II_Formulario.doc", "MO43000_tabela.xlsx"})

    def test_zip_cp850_filenames_are_readable(self):
        from parsers.zip_parser import ZipPackageParser
        # ZIP do Explorer: bytes cp850 sem flag UTF-8, que o zipfile decodifica como cp437.
        info = zipfile.ZipInfo("Anexo_Instrução.doc".encode("cp850").decode("cp437"))
        self.assertEqual(ZipPackageParser._display_name(info), "Anexo_Instrução.doc")

    def test_csv_from_excel_ptbr(self):
        csv_file = self.temp_path / "tarifas.csv"
        csv_file.write_bytes("Serviço;Tarifa\nAvaliação;R$ 3.100,00\n".encode("cp1252"))
        text = self._full_text(csv_file)
        self.assertIn("Avaliação", text)
        self.assertIn("R$ 3.100,00", text)

    def test_pdf_without_text_has_clear_error(self):
        from parsers.base import EmptyDocumentError
        scanned = self.temp_path / "digitalizado.pdf"
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(scanned, "wb") as handle:
            writer.write(handle)
        with self.assertRaises(EmptyDocumentError) as ctx:
            DocumentParserFactory.parse_file(scanned)
        self.assertIn("digitalizado", str(ctx.exception))

    def test_document_converter(self):
        title = "Normativo Teste"
        content = "Linha 1 do normativo.\nLinha 2 do normativo."
        pages = [{"page_number": 1, "section_title": "Regras Geral", "text": content}]

        for fmt in ["pdf", "docx", "txt", "md", "rtf", "odt", "html"]:
            output_bytes = DocumentConverter.convert_text_to_format(
                title=title, content=content, target_format=fmt, pages=pages, code="MN_001", friendly_name="Normativo"
            )
            self.assertIsInstance(output_bytes, bytes)
            self.assertGreater(len(output_bytes), 10)

    def test_pdf_export_is_valid_and_multipage(self):
        import io
        from pypdf import PdfReader
        pages = [{"page_number": i, "section_title": f"Seção {i}", "text": "Linha de ação (teste)\n" * 60} for i in range(3)]
        data = DocumentConverter.convert_text_to_format("Título", "", "pdf", pages, "MN_1", "Normativo")
        reader = PdfReader(io.BytesIO(data), strict=True)
        self.assertGreater(len(reader.pages), 2)
        self.assertIn("Linha de ação (teste)", reader.pages[0].extract_text())

    def test_docx_export_survives_control_chars(self):
        import io
        import xml.dom.minidom
        data = DocumentConverter.convert_text_to_format("T", "quebra\x0cde página\x07", "docx")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml.dom.minidom.parseString(z.read("word/document.xml"))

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
