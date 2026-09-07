"""Cria Atlas.lnk no Desktop apontando para dist/Atlas/Atlas.exe."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "dist" / "Atlas" / "Atlas.exe"
WORKDIR = ROOT / "dist" / "Atlas"


def main() -> int:
    if not TARGET.is_file():
        print(f"ERRO: {TARGET} nao encontrado; compile antes.", file=sys.stderr)
        return 1
    try:
        from win32com.client import Dispatch
    except ImportError as exc:
        print(f"AVISO: pywin32 indisponivel ({exc}); atalho nao criado.", file=sys.stderr)
        return 0
    try:
        shell = Dispatch("WScript.Shell")
        desktop = shell.SpecialFolders("Desktop")
        link_path = os.path.join(desktop, "Atlas.lnk")
        shortcut = shell.CreateShortCut(link_path)
        shortcut.TargetPath = str(TARGET)
        shortcut.WorkingDirectory = str(WORKDIR)
        shortcut.IconLocation = str(TARGET)
        shortcut.save()
    except Exception as exc:  # noqa: BLE001 - melhor avisar do que quebrar o build
        print(f"AVISO: nao foi possivel criar o atalho no Desktop: {exc}", file=sys.stderr)
        return 0
    print(f"Atalho criado em {link_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
