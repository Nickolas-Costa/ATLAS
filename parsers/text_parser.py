"""
Parser para Arquivos de Texto (.txt, .md) e Normativos Estruturados
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser

class TextDocumentParser(BaseDocumentParser):
    def parse(self, file_path: Path) -> Dict[str, Any]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        filename = file_path.stem

        # Extração heurística de Código e Vigência
        code = self._extract_code(filename, content)
        title = self._extract_title(filename, content)
        category = self._extract_category(code, title, content)
        version_label, effective_date = self._extract_version_and_date(filename, content)

        # Divisão em seções/páginas simuladas (se houver marcadores ou quebras duplas)
        raw_sections = re.split(r'\n(?=[#=]{1,3}\s+|\b(?:CAP[IÍ]TULO|ITEM|SE[CÇ][AÃ]O|ART\.?)\s+\d+)', content)
        if len(raw_sections) <= 1:
            # Divide por blocos de parágrafos grandes
            raw_sections = [p.strip() for p in content.split("\n\n") if p.strip()]

        pages = []
        for idx, sec in enumerate(raw_sections, 1):
            sec = sec.strip()
            if not sec:
                continue
            lines = sec.split("\n")
            first_line = lines[0].replace("#", "").strip()
            sec_title = first_line[:60] if len(first_line) > 5 else f"Item {idx}"

            pages.append({
                "page_number": idx,
                "section_title": sec_title,
                "text": sec,
                "tables": []
            })

        return {
            "code": code,
            "title": title,
            "category": category,
            "version_label": version_label,
            "effective_date": effective_date,
            "total_pages": len(pages),
            "pages": pages
        }

    def _extract_code(self, filename: str, content: str) -> str:
        # Busca padrões como MN_HAB_001, MN-RH-020, CO_123, OR_45
        match = re.search(r'\b(MN[-_][A-Z0-9]+[-_]\d+|CO[-_]\d+|OR[-_]\d+|TAB[-_][A-Z0-9]+)\b', filename, re.IGNORECASE)
        if match:
            return match.group(1).upper().replace("-", "_")
        match_content = re.search(r'\b(MN[-_ ][A-Z0-9]+[-_ ]\d+|CO[-_ ]\d+|OR[-_ ]\d+)\b', content[:400], re.IGNORECASE)
        if match_content:
            return match_content.group(1).upper().replace("-", "_").replace(" ", "_")
        return re.sub(r'[^A-Za-z0-9_]', '_', filename).upper()[:25]

    def _extract_title(self, filename: str, content: str) -> str:
        lines = [l.strip() for l in content.split("\n") if l.strip()]
        if lines and len(lines[0]) < 100:
            return lines[0].replace("#", "").strip()
        return filename.replace("_", " ").replace("-", " ").title()

    def _extract_category(self, code: str, title: str, content: str) -> str:
        text = f"{code} {title} {content[:500]}".lower()
        if "hab" in text or "imob" in text or "habita" in text:
            return "Habitação & Crédito Imobiliário"
        if "rh" in text or "pessoal" in text or "funcionario" in text or "ferias" in text:
            return "Recursos Humanos & Gestão"
        if "taxa" in text or "tabela" in text or "tarif" in text:
            return "Tabelas & Tarifas Operacionais"
        if "cred" in text or "emprestimo" in text or "consign" in text:
            return "Crédito Comercial"
        if "fgts" in text or "pis" in text:
            return "Fundos de Governo (FGTS/PIS)"
        return "Normativo Geral"

    def _extract_version_and_date(self, filename: str, content: str) -> (str, str):
        # 1. Tentar extrair do cabeçalho explícito no início do conteúdo
        header_ver = re.search(r'(?:vers[aã]o|versao)\s*:\s*([^|\n]+)', content[:400], re.IGNORECASE)
        header_date = re.search(r'(?:vig[eê]ncia|vigencia)\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}/[0-9]{4}|[a-zA-ZçÇ]+/[0-9]{4})', content[:400], re.IGNORECASE)

        if header_ver:
            v_label = header_ver.group(1).strip()
            eff_date = header_date.group(1).strip() if header_date else "2026-03-01"
            return v_label, eff_date

        # 2. Procura versão e mês no filename
        v_match = re.search(r'\bv(\d+)\b', filename, re.IGNORECASE)
        ver_num = v_match.group(1) if v_match else "1"

        month_map = {
            "jan": ("01", "Janeiro"), "fev": ("02", "Fevereiro"), "mar": ("03", "Março"),
            "abr": ("04", "Abril"), "mai": ("05", "Maio"), "jun": ("06", "Junho"),
            "jul": ("07", "Julho"), "ago": ("08", "Agosto"), "set": ("09", "Setembro"),
            "out": ("10", "Outubro"), "nov": ("11", "Novembro"), "dez": ("12", "Dezembro")
        }

        for m_key, (m_num, m_name) in month_map.items():
            if m_key in filename.lower():
                year_match = re.search(r'(202[4-9])', filename)
                year = year_match.group(1) if year_match else "2026"
                return f"v{ver_num} - {m_name}/{year}", f"{year}-{m_num}-01"

        date_match = re.search(r'\b(202[4-9])[-_](0[1-9]|1[0-2])\b', filename)
        if date_match:
            eff_date = f"{date_match.group(1)}-{date_match.group(2)}-01"
            m_idx = int(date_match.group(2)) - 1
            month_names = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
            v_label = f"v{ver_num} - {month_names[m_idx]}/{date_match.group(1)}"
            return v_label, eff_date

        from datetime import datetime
        now = datetime.now()
        return f"v{ver_num} - Vigência {now.strftime('%m/%Y')}", now.strftime("%Y-%m-01")
