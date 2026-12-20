"""
Parser para Planilhas Excel (.xlsx, .csv) de Tarifas e Formulários Mensais
"""

import csv
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class XlsxDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        pages_data = []
        raw_text_accum = []

        if file_path.suffix.lower() == ".csv":
            try:
                raw = file_path.read_bytes()
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("cp1252", errors="replace")  # CSV do Excel em pt-BR
                try:
                    dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
                except csv.Error:
                    dialect = csv.excel
                rows = list(csv.reader(text.splitlines(), dialect))
                table_md = self._rows_to_markdown_table(rows)
                pages_data.append({
                    "page_number": 1,
                    "section_title": "Planilha / Tabela de Dados",
                    "text": table_md,
                    "tables": [table_md]
                })
                raw_text_accum.append(table_md)
            except Exception as e:
                raise InvalidDocumentError(f"CSV inválido ({file_path.name}): {e}") from e
        else:
            # XLSX nativo via ZipFile XML (Zero dependências obrigatórias)
            try:
                shared_strings = []
                with zipfile.ZipFile(file_path) as z:
                    if "xl/sharedStrings.xml" in z.namelist():
                        ss_tree = ET.fromstring(z.read("xl/sharedStrings.xml"))
                        ns = {'ns': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                        for si in ss_tree.findall('.//ns:si', ns):
                            t = si.find('.//ns:t', ns)
                            shared_strings.append(t.text if t is not None and t.text else "")

                    # Lê a primeira planilha
                    if "xl/worksheets/sheet1.xml" in z.namelist():
                        s_tree = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
                        ns = {'ns': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                        rows = []
                        for r in s_tree.findall('.//ns:row', ns):
                            row_vals = []
                            for c in r.findall('.//ns:c', ns):
                                t_attr = c.get('t')
                                v = c.find('.//ns:v', ns)
                                val_text = ""
                                if v is not None and v.text:
                                    if t_attr == 's' and int(v.text) < len(shared_strings):
                                        val_text = shared_strings[int(v.text)]
                                    else:
                                        val_text = v.text
                                row_vals.append(val_text)
                            if any(row_vals):
                                rows.append(row_vals)

                        table_md = self._rows_to_markdown_table(rows)
                        pages_data.append({
                            "page_number": 1,
                            "section_title": "Tabela Operacional de Tarifas / Formulário",
                            "text": table_md,
                            "tables": [table_md]
                        })
                        raw_text_accum.append(table_md)
            except Exception as e:
                raise InvalidDocumentError(f"XLSX inválido ({file_path.name}): {e}") from e

        raw_content = "\n".join(raw_text_accum)
        filename = file_path.stem
        code = self._text_fallback._extract_code(filename, raw_content)
        title = self._text_fallback._extract_title(filename, raw_content)
        category = self._text_fallback._extract_category(code, title, raw_content)
        v_label, eff_date = self._text_fallback._extract_version_and_date(filename, raw_content)

        return {
            "code": code,
            "title": title,
            "category": "Tabelas & Tarifas Operacionais",
            "version_label": v_label,
            "effective_date": eff_date,
            "total_pages": len(pages_data),
            "pages": pages_data
        }

    def _rows_to_markdown_table(self, rows: List[List[str]]) -> str:
        if not rows:
            return ""
        max_cols = max(len(r) for r in rows)
        norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]

        header = norm_rows[0]
        separator = ["---"] * max_cols
        data_rows = norm_rows[1:]

        md_lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(separator) + " |"
        ]
        for row in data_rows[:150]: # Limite seguro para tabelas gigantes
            md_lines.append("| " + " | ".join(row) + " |")

        return "\n".join(md_lines)
