"""
Parser Nativo para Pacotes ZIP de Normativos CAIXA (Ex: MO 43000 - Imobiliário PF)
Descompacta e consolida múltiplos arquivos dependentes (manuais, anexos, formulários) em um único pacote normativo.
"""

import zipfile
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser

class ZipPackageParser(BaseDocumentParser):
    def parse(self, file_path: Path) -> Dict[str, Any]:
        from parsers.parser_factory import DocumentParserFactory

        temp_dir = Path(tempfile.mkdtemp(prefix="caixa_zip_"))
        pages_accum = []
        sub_files_meta = []

        try:
            with zipfile.ZipFile(file_path, 'r') as z:
                z.extractall(temp_dir)

            # Encontrar todos os arquivos suportados descompactados
            supported_exts = {".rtf", ".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md"}
            extracted_files = [f for f in temp_dir.rglob("*") if f.is_file() and f.suffix.lower() in supported_exts]

            # Ordenar para que manuais principais fiquem primeiro
            extracted_files.sort(key=lambda x: (0 if "mo" in x.name.lower() or "mn" in x.name.lower() or "principal" in x.name.lower() else 1, x.name))

            page_counter = 1
            for ext_file in extracted_files:
                sub_parsed = DocumentParserFactory.parse_file(ext_file)
                sub_pages = sub_parsed.get("pages", [])

                sub_files_meta.append(f"{ext_file.name} ({len(sub_pages)} itens)")

                for page in sub_pages:
                    sec_title = page.get("section_title", "Seção")
                    page_text = page.get("text", "")

                    pages_accum.append({
                        "page_number": page_counter,
                        "section_title": f"[{ext_file.stem}] {sec_title}",
                        "text": f"--- Arquivo do Pacote: {ext_file.name} ---\n{page_text}",
                        "tables": page.get("tables", [])
                    })
                    page_counter += 1

        except Exception as e:
            print(f"[ZipParser] Erro ao descompactar pacote ZIP {file_path.name}: {e}")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

        package_name = file_path.stem
        code = package_name.upper().replace(" ", "_")

        return {
            "code": code,
            "title": f"Pacote Normativo Unificado ({len(sub_files_meta)} arquivos)",
            "category": "Pacote Normativo (ZIP)",
            "version_label": "v1 - Pacote Vigente",
            "effective_date": "2026-03-01",
            "total_pages": len(pages_accum) if pages_accum else 1,
            "pages": pages_accum if pages_accum else [{
                "page_number": 1,
                "section_title": "Pacote Sem Arquivos Válidos",
                "text": "Nenhum arquivo legível encontrado no pacote ZIP.",
                "tables": []
            }]
        }
