# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller single-file (onefile) build for the Atlas Windows desktop application."""

import os
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_all


ROOT = Path(SPECPATH).resolve()
if not (ROOT / "VERSION").is_file():
    ROOT = ROOT.parent
if not (ROOT / "VERSION").is_file():
    raise FileNotFoundError(f"VERSION nao encontrado a partir de {SPECPATH}")
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:[-+].*)?", VERSION)
if not match:
    raise ValueError(f"VERSION invalida: {VERSION!r}; use MAJOR.MINOR.PATCH")

numeric_version = tuple(map(int, match.groups())) + (0,)
work_dir = ROOT / "build"
work_dir.mkdir(parents=True, exist_ok=True)
version_file = work_dir / "atlas-version-info.txt"
version_file.write_text(
    f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numeric_version}, prodvers={numeric_version},
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041604B0', [
      StringStruct('CompanyName', 'Atlas'),
      StringStruct('FileDescription', 'Atlas - Ferramenta de Orientacao em meio a Informacao'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('InternalName', 'Atlas'),
      StringStruct('OriginalFilename', 'Atlas-Standalone.exe'),
      StringStruct('ProductName', 'Atlas'),
      StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1046, 1200])])])
""",
    encoding="utf-8",
)

icon_candidates = [
    os.environ.get("ATLAS_ICON"),
    str(ROOT / "packaging" / "atlas.ico"),
    str(work_dir / "atlas.ico"),
]
icon = next((candidate for candidate in icon_candidates if candidate and Path(candidate).is_file()), None)

datas = [
    (str(ROOT / "ui"), "ui"),
    (str(ROOT / "sample_data"), "sample_data"),
    (str(ROOT / "seed_data"), "seed_data"),
    (str(ROOT / "VERSION"), "."),
]
binaries = []
hiddenimports = [
    "bottle",
    "clr",
    "clr_loader",
    "llama_cpp",
    "proxy_tools",
    "pypdf",
    "pythonnet",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "webview.platforms.mshtml",
]

for package in ("webview", "pythonnet", "clr_loader", "llama_cpp"):
    try:
        package_datas, package_binaries, package_hiddenimports = collect_all(package)
        datas += package_datas
        binaries += package_binaries
        hiddenimports += package_hiddenimports
    except Exception as e:
        print(f"Aviso ao coletar {package}: {e}")


a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Atlas-Standalone",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
    version=str(version_file),
    uac_admin=False,
)
