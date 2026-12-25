"""Entrada principal do aplicativo desktop Atlas."""

import argparse
import ctypes
import logging
import os
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

import config
from core.updater import create_installed_update_manager
from rag.assistant import AtlasAssistant
from server import create_server, get_version


class SingleInstance:
    def __init__(self):
        self.handle = None

    def acquire(self):
        if sys.platform != "win32":
            return True
        self.handle = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\AtlasDesktopApp")
        return bool(self.handle) and ctypes.windll.kernel32.GetLastError() != 183

    def close(self):
        if self.handle:
            ctypes.windll.kernel32.CloseHandle(self.handle)
            self.handle = None


def focus_existing_window() -> bool:
    """Traz a janela do Atlas já aberta para frente (2ª instância)."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "Atlas")
        if not hwnd:
            return False
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def show_error(message, title="Atlas"):
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, str(message), title, 0x10)
    else:
        print(f"{title}: {message}", file=sys.stderr)


def configure_logging():
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=config.LOGS_DIR / "atlas.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )


def preload_initial_samples(assistant):
    if assistant.get_catalog():
        return
    samples = [
        ("MN_HAB_001_v1_Fev2026.txt", "Habitação SBPE", "MN_HAB_001"),
        ("TAB_TARIFAS_2026_03.txt", "Tabela de Tarifas", "TAB_TARIFAS"),
    ]
    for filename, friendly_name, code in samples:
        source = config.SAMPLE_DATA_DIR / filename
        if source.exists():
            assistant.ingest_by_category(source, friendly_name, custom_code=code)


def open_app_window(url, update_manager=None):
    if getattr(sys, "frozen", False):
        try:
            meipass = Path(getattr(sys, "_MEIPASS", sys.executable)).resolve()
            if meipass.is_file():
                meipass = meipass.parent
            pydll = list(meipass.glob("python3*.dll"))
            if pydll and "PYTHONNET_PYDLL" not in os.environ:
                os.environ["PYTHONNET_PYDLL"] = str(pydll[0])
        except Exception as err:
            logging.debug("Não foi possível pré-configurar PYTHONNET_PYDLL: %s", err)

    try:
        import webview
    except Exception as err:
        logging.warning("pywebview indisponível (%s); alternando para navegador padrão.", err)
        return False

    try:
        window = webview.create_window("Atlas", url, width=1280, height=860, min_size=(1024, 640), maximized=True)
        if update_manager:
            update_manager.quit_callback = window.destroy
        try:
            webview.start(private_mode=False, storage_path=str(config.DATA_ROOT / "webview"))
        except TypeError:
            webview.start()
        return True
    except Exception as exc:
        logging.warning("Falha ao abrir janela pywebview (%s); alternando para navegador padrão.", exc)
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Atlas - app desktop local-first")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=config.SERVER_PORT)
    args = parser.parse_args(argv)

    configure_logging()
    instance = SingleInstance()
    if not instance.acquire():
        if focus_existing_window():
            return 0
        show_error("O Atlas já está em execução.", "Atlas")
        return 1

    server = None
    server_thread = None
    update_manager = None
    try:
        config.migrate_legacy_data()
        assistant = AtlasAssistant()
        assistant.professions.ensure_seeded(config.PROFESSIONS_SEED)
        preload_initial_samples(assistant)
        token = secrets.token_urlsafe(32)
        update_manager = create_installed_update_manager()
        server = create_server(assistant, token, args.port, update_manager)
        server_thread = threading.Thread(target=server.serve_forever, name="atlas-http", daemon=True)
        server_thread.start()
        if update_manager:
            update_manager.quit_callback = server.shutdown  # modo navegador; a janela substitui
            update_manager.start_daily_check()
        url = f"http://{config.SERVER_HOST}:{server.server_port}/?token={token}"
        logging.info("Atlas %s iniciado na porta %s", get_version(), server.server_port)

        if args.no_browser:
            print(f"Atlas em {url}")
            server_thread.join()
        elif args.browser or not open_app_window(url, update_manager):
            if update_manager:
                # A janela pode ter falhado depois de apontar o callback para window.destroy.
                update_manager.quit_callback = server.shutdown
            webbrowser.open(url)
            server_thread.join()
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        logging.exception("Falha fatal na inicialização")
        show_error(f"Não foi possível iniciar o Atlas. Consulte o log em:\n{config.LOGS_DIR}\n\n{exc}")
        return 1
    finally:
        if update_manager:
            update_manager.shutdown()
        if server:
            server.shutdown()
            server.server_close()
        if server_thread and server_thread.is_alive():
            server_thread.join(timeout=5)
        instance.close()


if __name__ == "__main__":
    sys.exit(main())
