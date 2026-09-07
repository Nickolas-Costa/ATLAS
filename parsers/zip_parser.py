"""
Parser Nativo para Pacotes ZIP de Normativos (Ex: MO 43000 - Imobiliário PF)
Descompacta e consolida múltiplos arquivos dependentes (manuais, anexos, formulários) em um único pacote normativo.
"""

import zipfile
import tempfile
import shutil
import stat
from pathlib import Path
from pathlib import PurePosixPath
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, ArchiveSecurityError, EmptyDocumentError

class ZipPackageParser(BaseDocumentParser):
    MAX_ENTRIES = 500
    MAX_FILE_SIZE = 50 * 1024 * 1024
    MAX_TOTAL_SIZE = 200 * 1024 * 1024
    MAX_COMPRESSION_RATIO = 100

    def _validate_members(self, members: List[zipfile.ZipInfo]) -> None:
        if len(members) > self.MAX_ENTRIES:
            raise ArchiveSecurityError(f"ZIP excede o limite de {self.MAX_ENTRIES} entradas")

        total_size = 0
        for member in members:
            normalized_name = member.filename.replace("\\", "/")
            path = PurePosixPath(normalized_name)
            if (
                not normalized_name
                or "\x00" in normalized_name
                or normalized_name.startswith("/")
                or path.is_absolute()
                or ".." in path.parts
                or (path.parts and ":" in path.parts[0])
            ):
                raise ArchiveSecurityError(f"Caminho inseguro no ZIP: {member.filename!r}")

            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ArchiveSecurityError(f"Link simbólico não permitido no ZIP: {member.filename}")
            if member.flag_bits & 0x1:
                raise ArchiveSecurityError(f"Entrada criptografada não permitida: {member.filename}")
            if member.file_size > self.MAX_FILE_SIZE:
                raise ArchiveSecurityError(f"Entrada do ZIP excede o limite: {member.filename}")

            total_size += member.file_size
            if total_size > self.MAX_TOTAL_SIZE:
                raise ArchiveSecurityError("Conteúdo descompactado do ZIP excede o limite total")
            if member.file_size and member.file_size / max(member.compress_size, 1) > self.MAX_COMPRESSION_RATIO:
                raise ArchiveSecurityError(f"Taxa de expansão abusiva no ZIP: {member.filename}")

    def _extract_supported(self, archive: zipfile.ZipFile, member: zipfile.ZipInfo, destination: Path) -> Path:
        target = destination.joinpath(*PurePosixPath(member.filename.replace("\\", "/")).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with archive.open(member, "r") as source, open(target, "wb") as output:
            while True:
                block = source.read(1024 * 1024)
                if not block:
                    break
                written += len(block)
                if written > self.MAX_FILE_SIZE or written > member.file_size:
                    raise ArchiveSecurityError(f"Tamanho descompactado divergente: {member.filename}")
                output.write(block)
        if written != member.file_size:
            raise ArchiveSecurityError(f"Tamanho descompactado divergente: {member.filename}")
        return target

    def parse(self, file_path: Path) -> Dict[str, Any]:
        from parsers.parser_factory import DocumentParserFactory

        temp_dir = Path(tempfile.mkdtemp(prefix="caixa_zip_"))
        pages_accum = []
        sub_files_meta = []

        try:
            with zipfile.ZipFile(file_path, 'r') as z:
                members = z.infolist()
                self._validate_members(members)
                supported_exts = {".rtf", ".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md"}
                extracted_files = [
                    self._extract_supported(z, member, temp_dir)
                    for member in members
                    if not member.is_dir() and Path(member.filename).suffix.lower() in supported_exts
                ]

            if not extracted_files:
                raise EmptyDocumentError("Nenhum arquivo suportado encontrado no pacote ZIP")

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
            "total_pages": len(pages_accum),
            "pages": pages_accum
        }
