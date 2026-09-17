"""
Módulo de Conversão e Exportação de Documentos (100% Offline & Nativo)
Permite salvar/converter qualquer documento da biblioteca ou texto avulso para os formatos:
PDF, DOCX, TXT, RTF, ODT e HTML.
"""

import html
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List, Optional

class DocumentConverter:
    @staticmethod
    def convert_text_to_format(
        title: str,
        content: str,
        target_format: str,
        pages: Optional[List[Dict[str, Any]]] = None,
        code: str = "DOC",
        friendly_name: str = "Documento"
    ) -> bytes:
        """Converte o conteúdo do documento para o formato de destino especificado."""
        fmt = target_format.lower().lstrip(".")

        if fmt == "txt":
            return DocumentConverter._to_txt(title, content, pages)
        elif fmt == "html":
            return DocumentConverter._to_html(title, content, pages, code, friendly_name)
        elif fmt == "rtf":
            return DocumentConverter._to_rtf(title, content, pages)
        elif fmt == "docx":
            return DocumentConverter._to_docx(title, content, pages)
        elif fmt == "odt":
            return DocumentConverter._to_odt(title, content, pages)
        elif fmt == "pdf":
            return DocumentConverter._to_pdf(title, content, pages, code, friendly_name)
        else:
            raise ValueError(f"Formato de conversão não suportado: {target_format}")

    @staticmethod
    def _to_txt(title: str, content: str, pages: Optional[List[Dict[str, Any]]]) -> bytes:
        lines = [f"=== {title} ===", ""]
        if pages:
            for p in pages:
                num = p.get("page_number", 1)
                sec = p.get("section_title", "")
                text = p.get("text", "")
                lines.append(f"--- Página {num}: {sec} ---")
                lines.append(text)
                lines.append("")
        else:
            lines.append(content)
        return "\n".join(lines).encode("utf-8")

    @staticmethod
    def _to_html(title: str, content: str, pages: Optional[List[Dict[str, Any]]], code: str, friendly_name: str) -> bytes:
        safe_title = html.escape(title)
        safe_friendly = html.escape(friendly_name)
        safe_code = html.escape(code)
        
        body_html = []
        if pages:
            for p in pages:
                num = p.get("page_number", 1)
                sec = html.escape(p.get("section_title", ""))
                text = html.escape(p.get("text", "")).replace("\n", "<br>")
                body_html.append(f'<section class="page"><h3>Página {num} — {sec}</h3><p>{text}</p></section>')
        else:
            safe_text = html.escape(content).replace("\n", "<br>")
            body_html.append(f'<section class="content"><p>{safe_text}</p></section>')

        full_html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>{safe_title}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, sans-serif; margin: 40px; color: #1e293b; background: #f8fafc; line-height: 1.6; }}
        .header {{ border-bottom: 2px solid #0284c7; padding-bottom: 15px; margin-bottom: 25px; }}
        h1 {{ color: #0f172a; margin: 0 0 8px 0; font-size: 24px; }}
        .meta {{ font-size: 13px; color: #64748b; font-weight: 600; }}
        .page {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }}
        h3 {{ color: #0284c7; font-size: 16px; margin-top: 0; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{safe_title}</h1>
        <div class="meta">{safe_friendly} [{safe_code}]</div>
    </div>
    {"".join(body_html)}
</body>
</html>"""
        return full_html.encode("utf-8")

    @staticmethod
    def _to_rtf(title: str, content: str, pages: Optional[List[Dict[str, Any]]]) -> bytes:
        def rtf_escape(text: str) -> str:
            res = []
            for ch in text:
                code = ord(ch)
                if code > 127:
                    res.append(f"\\u{code}?")
                elif ch in ('\\', '{', '}'):
                    res.append(f"\\{ch}")
                elif ch == '\n':
                    res.append("\\par\n")
                else:
                    res.append(ch)
            return "".join(res)

        rtf_parts = [
            r"{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}}",
            r"\viewkind4\uc1\f0\fs24 ",
            r"\b\fs32 " + rtf_escape(title) + r"\b0\fs24\par\par "
        ]

        if pages:
            for p in pages:
                num = p.get("page_number", 1)
                sec = p.get("section_title", "")
                text = p.get("text", "")
                rtf_parts.append(r"\b\fs26 P\'e1gina " + str(num) + " - " + rtf_escape(sec) + r"\b0\fs24\par ")
                rtf_parts.append(rtf_escape(text) + r"\par\par ")
        else:
            rtf_parts.append(rtf_escape(content) + r"\par ")

        rtf_parts.append("}")
        return "".join(rtf_parts).encode("ascii", errors="ignore")

    @staticmethod
    def _to_docx(title: str, content: str, pages: Optional[List[Dict[str, Any]]]) -> bytes:
        import io
        buffer = io.BytesIO()

        paragraphs = []
        if pages:
            for p in pages:
                sec = p.get("section_title", "")
                text = p.get("text", "")
                paragraphs.append(f"Página {p.get('page_number', 1)}: {sec}")
                paragraphs.extend(text.splitlines())
        else:
            paragraphs = content.splitlines()

        p_xmls = []
        p_xmls.append(f'<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>{html.escape(title)}</w:t></w:r></w:p>')
        for line in paragraphs:
            if line.strip():
                p_xmls.append(f'<w:p><w:r><w:t>{html.escape(line.strip())}</w:t></w:r></w:p>')

        doc_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {"".join(p_xmls)}
  </w:body>
</w:document>"""

        content_types_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

        rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", content_types_xml)
            z.writestr("_rels/.rels", rels_xml)
            z.writestr("word/document.xml", doc_xml)

        return buffer.getvalue()

    @staticmethod
    def _to_odt(title: str, content: str, pages: Optional[List[Dict[str, Any]]]) -> bytes:
        import io
        buffer = io.BytesIO()

        text_elements = [f'<text:h text:outline-level="1">{html.escape(title)}</text:h>']
        if pages:
            for p in pages:
                text_elements.append(f'<text:h text:outline-level="2">Página {p.get("page_number", 1)} - {html.escape(p.get("section_title", ""))}</text:h>')
                for line in p.get("text", "").splitlines():
                    if line.strip():
                        text_elements.append(f'<text:p>{html.escape(line.strip())}</text:p>')
        else:
            for line in content.splitlines():
                if line.strip():
                    text_elements.append(f'<text:p>{html.escape(line.strip())}</text:p>')

        content_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">
  <office:body>
    <office:text>
      {"".join(text_elements)}
    </office:text>
  </office:body>
</office:document-content>"""

        manifest_xml = """<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
  <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>
  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
</manifest:manifest>"""

        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
            z.writestr("META-INF/manifest.xml", manifest_xml)
            z.writestr("content.xml", content_xml)

        return buffer.getvalue()

    @staticmethod
    def _to_pdf(title: str, content: str, pages: Optional[List[Dict[str, Any]]], code: str, friendly_name: str) -> bytes:
        # Gera documento PDF legível nativo com estrutura estática simplificada
        lines_out = [f"%PDF-1.4"]
        lines_out.append("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj")
        lines_out.append("2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj")
        lines_out.append("3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj")
        lines_out.append("4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj")

        stream_lines = [
            "BT",
            "/F1 18 Tf",
            "50 740 Td",
            f"({title[:60].encode('latin-1', 'ignore').decode('latin-1')}) Tj",
            "0 -24 Td",
            "/F1 11 Tf",
            f"({friendly_name[:60].encode('latin-1', 'ignore').decode('latin-1')} [{code[:30]}]) Tj",
            "0 -30 Td",
        ]

        text_to_render = content
        if pages:
            text_to_render = "\n\n".join(f"=== Page {p.get('page_number',1)}: {p.get('section_title','')}\n{p.get('text','')}" for p in pages)

        for l in text_to_render.splitlines()[:30]:
            clean_l = l.strip().replace("(", "\\(").replace(")", "\\)")
            if clean_l:
                escaped = clean_l[:80].encode('latin-1', 'ignore').decode('latin-1')
                stream_lines.append(f"({escaped}) Tj")
                stream_lines.append("0 -16 Td")

        stream_lines.append("ET")
        stream_content = "\n".join(stream_lines)

        lines_out.append(f"5 0 obj\n<< /Length {len(stream_content)} >>\nstream\n{stream_content}\nendstream\nendobj")
        lines_out.append("xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000062 00000 n \n0000000117 00000 n \n0000000244 00000 n \n0000000318 00000 n \ntrailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n500\n%%EOF")

        return "\n".join(lines_out).encode("latin-1", errors="ignore")
