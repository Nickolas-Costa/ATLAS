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

from core.jobguard import checkpoint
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

    @staticmethod
    def _display_name(member: zipfile.ZipInfo) -> str:
        # ZIPs do Explorer/WinRAR sem flag UTF-8 gravam nomes em cp850; o zipfile lê como cp437.
        if member.flag_bits & 0x800:
            return member.filename
        try:
            return member.filename.encode("cp437").decode("cp850")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return member.filename

    @staticmethod
    def _is_junk(name: str) -> bool:
        parts = PurePosixPath(name.replace("\\", "/")).parts
        base = parts[-1] if parts else ""
        return (
            any(part in ("__MACOSX", ".DS_Store") for part in parts)
            or base.startswith(("~$", "."))
            or base.lower() in ("thumbs.db", "desktop.ini")
        )

    def parse(self, file_path: Path) -> Dict[str, Any]:
        from parsers.parser_factory import DocumentParserFactory
        from parsers.base import DocumentParserError

        supported_exts = set(DocumentParserFactory._parsers) - {".zip"}
        temp_dir = Path(tempfile.mkdtemp(prefix="atlas_zip_"))
        parsed_files = []
        skipped: List[str] = []

        try:
            with zipfile.ZipFile(file_path, "r") as z:
                members = z.infolist()
                self._validate_members(members)
                extracted = []
                for member in members:
                    if member.is_dir() or self._is_junk(member.filename):
                        continue
                    display = PurePosixPath(self._display_name(member).replace("\\", "/")).name
                    if Path(member.filename).suffix.lower() not in supported_exts:
                        skipped.append(f"{display} (formato não suportado)")
                        continue
                    extracted.append((display, self._extract_supported(z, member, temp_dir)))

            extracted.sort(key=lambda item: self._package_order_key(item[0], file_path.stem))
            for display, ext_file in extracted:
                checkpoint()
                try:
                    parsed_files.append((display, DocumentParserFactory.parse_file(ext_file)))
                except DocumentParserError as exc:
                    # Um anexo ilegível não pode derrubar o pacote inteiro; fica registrado no índice.
                    skipped.append(f"{display} ({exc})")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

        if not parsed_files:
            detail = f": {'; '.join(skipped[:5])}" if skipped else ""
            raise EmptyDocumentError(f"Nenhum arquivo legível encontrado no pacote ZIP{detail}")

        inventory = [f"Pacote com {len(parsed_files)} arquivo(s) indexado(s):"]
        inventory += [f"- {name} ({len(parsed['pages'])} seções)" for name, parsed in parsed_files]
        if skipped:
            inventory.append("Arquivos não indexados:")
            inventory += [f"- {item}" for item in skipped]
        pages_accum = [{
            "page_number": 1,
            "section_title": "Conteúdo do pacote",
            "text": "\n".join(inventory),
            "tables": [],
        }]
        for display, parsed in parsed_files:
            stem = Path(display).stem
            for page in parsed["pages"]:
                pages_accum.append({
                    "page_number": len(pages_accum) + 1,
                    "section_title": f"[{stem}] {page.get('section_title', 'Seção')}",
                    "text": f"--- Arquivo do Pacote: {display} ---\n{page.get('text', '')}",
                    "tables": page.get("tables", []),
                })

        main = parsed_files[0][1]
        return {
            "code": file_path.stem.upper().replace(" ", "_"),
            "title": main.get("title") or file_path.stem,
            "category": "Pacote Normativo (ZIP)",
            "version_label": main.get("version_label") or "v1",
            "effective_date": main.get("effective_date") or "",
            "total_pages": len(pages_accum),
            "pages": pages_accum,
        }

    @staticmethod
    def _package_order_key(name: str, package_stem: str):
        """Ordena o pacote: manual principal, depois demais textos, anexos por último.

        O primeiro arquivo define título/versão/vigência sugeridos do pacote inteiro.
        """
        path = PurePosixPath(name.lower())
        stem = path.stem
        is_annex = any(w in stem for w in ("anexo", "formul", "modelo", "tabela", "planilha", "checklist"))
        is_main = not is_annex and (
            stem == package_stem.lower() or "principal" in stem or "manual" in stem
        )
        text_first = 0 if path.suffix in (".doc", ".docx", ".rtf", ".pdf", ".odt", ".txt") else 1
        return (0 if is_main else 2 if is_annex else 1, text_first, name.lower())
