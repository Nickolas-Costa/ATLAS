"""
Entrada principal do app desktop Atlas (local-first, 100% offline).

Sobe o backend Python (server.py) em thread local e abre a janela própria
do app via pywebview. Sem pywebview instalado, abre no navegador local
como fallback — o backend e os dados continuam 100% locais.

Uso:
    python app.py [--port 8080] [--browser]
"""

import argparse
import sys
import threading
import time
import webbrowser
from pathlib import Path

import config
from run import get_version, preload_initial_samples, open_app_window
from server import run_server


def open_browser_delayed(url: str):
    time.sleep(1.2)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Atlas — app desktop local-first")
    parser.add_argument("--port", type=int, default=config.SERVER_PORT)
    parser.add_argument("--browser", action="store_true", help="Abrir no navegador em vez da janela do app")
    args = parser.parse_args()

    version = get_version()
    print("==================================================================")
    print(f"  ATLAS v{version} — app desktop (100% OFFLINE, local-first)")
    print("==================================================================")

    preload_initial_samples()

    url = f"http://{config.SERVER_HOST}:{args.port}"
    server_thread = threading.Thread(target=run_server, kwargs={"port": args.port}, daemon=True)
    server_thread.start()
    time.sleep(1.0)

    if args.browser:
        open_browser_delayed(url)
    elif not open_app_window(url):
        print("[Atlas] pywebview não instalado — abrindo no navegador local.")
        print("[Atlas] Para a janela própria do app: pip install pywebview")
        open_browser_delayed(url)

    try:
        server_thread.join()
    except KeyboardInterrupt:
        print("\nAtlas finalizado com sucesso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
