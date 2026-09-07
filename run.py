"""
Ponto de Entrada do Atlas (app desktop local-first).
Por padrão tenta abrir a janela própria do app (app.py / pywebview);
com --browser abre no navegador; com --no-browser só serve a API.
"""

import argparse
import sys
import threading
import time
import webbrowser
from pathlib import Path

import config
from rag.assistant import AtlasAssistant
from server import run_server


def get_version() -> str:
    version_file = Path(__file__).resolve().parent / "VERSION"
    try:
        return version_file.read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def preload_initial_samples():
    """Garante que as amostras iniciais estejam prontas caso seja a primeira execução."""
    assistant = AtlasAssistant()
    catalog = assistant.get_catalog()
    if not catalog:
        print("[Setup] Carregando normativos padrão de demonstração...")
        f1 = config.SAMPLE_DATA_DIR / "MN_HAB_001_v1_Fev2026.txt"
        if f1.exists():
            assistant.ingest_by_category(f1, friendly_name="Habitação SBPE", custom_code="MN_HAB_001")
        f3 = config.SAMPLE_DATA_DIR / "TAB_TARIFAS_2026_03.txt"
        if f3.exists():
            assistant.ingest_by_category(f3, friendly_name="Tabela de Tarifas", custom_code="TAB_TARIFAS")
        print("[Setup] Normativos indexados com sucesso!")


def open_browser_delayed(url):
    time.sleep(1.2)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def open_app_window(url: str) -> bool:
    """Abre a janela desktop própria do Atlas. Retorna False se pywebview não disponível."""
    try:
        import webview  # pywebview (dependência opcional: pip install pywebview)
    except ImportError:
        return False
    webview.create_window("Atlas", url, width=1280, height=860, min_size=(1024, 640))
    webview.start()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Atlas — app local-first (100% offline)")
    parser.add_argument("--app", action="store_true", help="Abrir na janela desktop própria (padrão)")
    parser.add_argument("--browser", action="store_true", help="Abrir no navegador em vez da janela do app")
    parser.add_argument("--no-browser", action="store_true", help="Não abrir nada, só servir a API local")
    parser.add_argument("--port", type=int, default=config.SERVER_PORT)
    args = parser.parse_args()

    version = get_version()
    print("==================================================================")
    print(f"  INICIALIZANDO ATLAS v{version} (100% OFFLINE, local-first)")
    print("==================================================================")

    preload_initial_samples()

    url = f"http://{config.SERVER_HOST}:{args.port}"

    use_browser = args.browser or args.no_browser
    if not use_browser:
        # Janela do app em thread paralela para não bloquear o servidor local
        server_thread = threading.Thread(target=run_server, kwargs={"port": args.port}, daemon=True)
        server_thread.start()
        time.sleep(1.0)
        if not open_app_window(url):
            print("[Atlas] pywebview não instalado — abrindo no navegador.")
            print("[Atlas] Para a janela própria do app: pip install pywebview")
            open_browser_delayed(url)
            try:
                server_thread.join()
            except KeyboardInterrupt:
                print("\nServidor finalizado com sucesso.")
        sys.exit(0)

    if not args.no_browser:
        threading.Thread(target=open_browser_delayed, args=(url,), daemon=True).start()

    run_server(port=args.port)
