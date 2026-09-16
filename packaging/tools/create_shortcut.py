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
        shell = Dispatch("WScript.Shell")
        desktop = shell.SpecialFolders("Desktop")
        if os.path.isdir(desktop):
            link_path = os.path.join(desktop, "Atlas.lnk")
            shortcut = shell.CreateShortCut(link_path)
            shortcut.TargetPath = str(TARGET)
            shortcut.WorkingDirectory = str(WORKDIR)
            shortcut.IconLocation = str(TARGET)
            shortcut.save()
            print(f"Atalho criado/atualizado em {link_path} (via win32com)")
            return 0
    except Exception:
        pass

    # Fallback nativo via PowerShell (detecta Desktop do OneDrive ou perfil local)
    try:
        import subprocess
        ps_cmd = (
            f"$d = [Environment]::GetFolderPath('Desktop'); "
            f"$p = Join-Path $d 'Atlas.lnk'; "
            f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p); "
            f"$s.TargetPath = '{TARGET}'; $s.WorkingDirectory = '{WORKDIR}'; "
            f"$s.IconLocation = '{TARGET}'; $s.Save(); Write-Host $p"
        )
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            link_out = res.stdout.strip()
            print(f"Atalho criado/atualizado no Desktop do usuario em {link_out} (via PowerShell)")
            return 0
        else:
            print(f"AVISO: falha ao criar atalho no Desktop: {res.stderr}", file=sys.stderr)
    except Exception as exc:
        print(f"AVISO: nao foi possivel criar o atalho no Desktop: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
