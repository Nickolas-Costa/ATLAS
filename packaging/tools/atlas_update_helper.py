"""Wait for Atlas to close, then apply a previously verified installer."""

import argparse
import ctypes
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path

EXPECTED_INSTALLER = re.compile(
    r"^Atlas-Setup-(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)-x64\.exe$"
)
SHA256_PATTERN = re.compile(r"^[a-fA-F0-9]{64}$")
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
ERROR_INVALID_PARAMETER = 87
APP_MUTEX = "Local\\AtlasDesktopApp"
MB_RETRYCANCEL_WARNING = 0x05 | 0x30
IDRETRY = 4
MUTEX_WAIT_SECONDS = 20


def _show_error(message: str) -> None:
    if os.name == "nt":
        message_box = ctypes.windll.user32.MessageBoxW
        message_box.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
        message_box.restype = ctypes.c_int
        message_box(None, message, "Atlas", 0x10)


def _ask_retry(message: str) -> bool:
    if os.name != "nt":
        return False
    message_box = ctypes.windll.user32.MessageBoxW
    message_box.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
    message_box.restype = ctypes.c_int
    return message_box(None, message, "Atlas", MB_RETRYCANCEL_WARNING) == IDRETRY


def _atlas_mutex_held() -> bool:
    """True enquanto alguma janela do Atlas (instalada ou não) segura o mutex de instância única."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenMutexW(SYNCHRONIZE, False, APP_MUTEX)
    if not handle:
        return False
    kernel32.CloseHandle(handle)
    return True


def _wait_for_other_instances(timeout=None) -> bool:
    timeout = MUTEX_WAIT_SECONDS if timeout is None else timeout
    # O instalador tem AppMutex: com /SUPPRESSMSGBOXES ele aborta (código 1) se o Atlas estiver aberto.
    while True:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not _atlas_mutex_held():
                return True
            time.sleep(0.5)
        if not _ask_retry(
            "O Atlas ainda está aberto em outra janela. Feche todas as janelas do Atlas "
            "e clique em Repetir para concluir a atualização."
        ):
            return False


def _resolve_expected_paths(args):
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")).resolve()
    expected_install = (local_app_data / "Programs" / "Atlas").resolve()
    expected_data = Path(
        os.environ.get("ATLAS_DATA_DIR", local_app_data / "Atlas")
    ).resolve()
    install_dir = Path(args.install_dir).resolve()
    data_dir = Path(args.data_dir).resolve()
    installer = Path(args.installer).resolve()
    cancel_file = Path(args.cancel_file).resolve()
    transaction_dir = installer.parent
    transaction_id = transaction_dir.name
    if install_dir != expected_install:
        raise ValueError("O caminho de instalação não corresponde à instalação por usuário do Atlas.")
    if data_dir != expected_data:
        raise ValueError("O caminho de dados do atualizador não corresponde ao Atlas.")
    if (
        transaction_dir.parent != (data_dir / "updates").resolve()
        or not re.fullmatch(r"[a-f0-9]{32}", transaction_id)
    ):
        raise ValueError("O instalador não está na pasta temporária de atualizações.")
    if cancel_file != (data_dir / f"update-cancel-{transaction_id}").resolve():
        raise ValueError("O caminho de cancelamento do atualizador não é válido.")
    if not EXPECTED_INSTALLER.fullmatch(installer.name):
        raise ValueError("O nome do instalador não corresponde a uma release estável do Atlas.")
    if not SHA256_PATTERN.fullmatch(args.sha256):
        raise ValueError("O SHA-256 informado é inválido.")
    if (
        args.parent_pid <= 0
        or args.parent_pid > 0xFFFFFFFF
        or args.parent_pid == os.getpid()
    ):
        raise ValueError("O processo do Atlas informado é inválido.")
    return install_dir, data_dir, installer, cancel_file


def _verify_parent_process(pid: int, install_dir: Path):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_uint32),
    ]
    kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    access = SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
    handle = kernel32.OpenProcess(access, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        if error == ERROR_INVALID_PARAMETER:
            return None
        raise OSError(error, "Não foi possível validar o processo do Atlas.")
    buffer = ctypes.create_unicode_buffer(32768)
    size = ctypes.c_ulong(len(buffer))
    if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
        error = ctypes.get_last_error()
        kernel32.CloseHandle(handle)
        raise OSError(error, "Não foi possível identificar o processo do Atlas.")
    process_path = Path(buffer.value).resolve()
    if process_path != (install_dir / "Atlas.exe").resolve():
        kernel32.CloseHandle(handle)
        raise ValueError("O processo aguardado não é a instalação esperada do Atlas.")
    return handle


def _wait_for_exit(handle, cancel_file: Path) -> bool:
    if handle is None:
        return not cancel_file.exists()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    try:
        while True:
            if cancel_file.exists():
                return False
            result = kernel32.WaitForSingleObject(handle, 1000)
            if result == WAIT_OBJECT_0:
                return not cancel_file.exists()
            if result != WAIT_TIMEOUT:
                raise OSError(ctypes.get_last_error(), "Falha ao aguardar o encerramento do Atlas.")
    finally:
        kernel32.CloseHandle(handle)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_result(data_dir: Path, status: str, version: str, message: str) -> None:
    result_path = data_dir / "update-result.json"
    temporary = result_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(
            {"status": status, "version": version, "message": message},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    os.replace(temporary, result_path)


def _relaunch_flag(cancel_file: Path) -> Path:
    return cancel_file.with_name(cancel_file.name.replace("update-cancel-", "update-relaunch-", 1))


def _remove_staged_files(installer: Path, cancel_file: Path) -> None:
    try:
        installer.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        logging.warning("Não foi possível remover o instalador temporário %s: %s", installer, exc)
    try:
        installer.parent.rmdir()
    except OSError as exc:
        logging.warning("Não foi possível remover a pasta temporária %s: %s", installer.parent, exc)
    for flag in (cancel_file, _relaunch_flag(cancel_file)):
        try:
            flag.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            logging.warning("Não foi possível remover o sinalizador temporário %s: %s", flag, exc)


def apply_update(args) -> int:
    install_dir, data_dir, installer, cancel_file = _resolve_expected_paths(args)
    match = EXPECTED_INSTALLER.fullmatch(installer.name)
    version = ".".join(match.groups())
    if not installer.is_file():
        raise FileNotFoundError("O instalador preparado não existe.")
    if _sha256(installer).lower() != args.sha256.lower():
        raise ValueError("O SHA-256 do instalador mudou antes da instalação.")

    parent_handle = _verify_parent_process(args.parent_pid, install_dir)
    if not _wait_for_exit(parent_handle, cancel_file):
        _remove_staged_files(installer, cancel_file)
        return 0

    if _sha256(installer).lower() != args.sha256.lower():
        raise ValueError("O SHA-256 do instalador mudou enquanto o Atlas aguardava o encerramento.")
    if not _wait_for_other_instances():
        _write_result(data_dir, "failed", version, "Atualização adiada: o Atlas continuava aberto.")
        _remove_staged_files(installer, cancel_file)
        return 0
    relaunch = _relaunch_flag(cancel_file).exists()
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    # /SILENT mostra só a barra de progresso: sem ela o usuário reabre o Atlas no meio
    # da instalação e o instalador aborta com arquivo em uso (código 5).
    result = subprocess.run(
        [
            str(installer),
            "/SILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            f"/LOG={log_dir / 'update-install.log'}",
        ],
        cwd=str(installer.parent),
        check=False,
    )
    if result.returncode != 0:
        message = (
            f"O instalador encerrou com código {result.returncode}. "
            f"Detalhes em {log_dir / 'update-install.log'}."
        )
        _write_result(data_dir, "failed", version, message)
        _show_error(f"Não foi possível atualizar o Atlas. {message}")
        return result.returncode or 1

    _write_result(data_dir, "installed", version, "Atualização instalada com sucesso.")
    _remove_staged_files(installer, cancel_file)
    if relaunch:
        subprocess.Popen([str(install_dir / "Atlas.exe")], cwd=str(install_dir), close_fds=True)
    return 0


def main(argv=None) -> int:
    if os.name != "nt":
        return 2
    parser = argparse.ArgumentParser(description="Aplicar uma atualização verificada do Atlas.")
    parser.add_argument("--installer", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--parent-pid", required=True, type=int)
    parser.add_argument("--install-dir", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--cancel-file", required=True)
    args = parser.parse_args(argv)
    try:
        return apply_update(args)
    except (OSError, ValueError) as exc:
        try:
            _, data_dir, installer, _ = _resolve_expected_paths(args)
            match = EXPECTED_INSTALLER.fullmatch(installer.name)
            version = ".".join(match.groups()) if match else "desconhecida"
            _write_result(data_dir, "failed", version, str(exc))
        except (OSError, ValueError):
            pass
        _show_error(f"Não foi possível atualizar o Atlas: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
