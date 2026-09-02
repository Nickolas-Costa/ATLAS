"""
Ponto de Entrada e Executável do Assistente RAG CAIXA
Inicia o servidor local offline e abre a interface no navegador.
"""

import sys
import webbrowser
import threading
import time
from pathlib import Path

import config
from rag.assistant import CaixaRAGAssistant
from server import run_server

def preload_initial_samples():
    """Garante que as amostras iniciais estejam prontas caso seja a primeira execução."""
    assistant = CaixaRAGAssistant()
    catalog = assistant.get_catalog()
    if not catalog:
        print("[Setup] Carregando normativos padrão de demonstração...")
        f1 = config.SAMPLE_DATA_DIR / "MN_HAB_001_v1_Fev2026.txt"
        if f1.exists():
            assistant.ingest_document(f1, auto_overwrite=True)
        f3 = config.SAMPLE_DATA_DIR / "TAB_TARIFAS_2026_03.txt"
        if f3.exists():
            assistant.ingest_document(f3, auto_overwrite=True)
        print("[Setup] Normativos indexados com sucesso!")

def open_browser_delayed(url):
    time.sleep(1.2)
    try:
        webbrowser.open(url)
    except Exception:
        pass

if __name__ == "__main__":
    print("==================================================================")
    print("  INICIALIZANDO ASSISTENTE DE DECISÕES & RAG CAIXA (100% OFFLINE)")
    print("==================================================================")
    
    preload_initial_samples()

    url = f"http://{config.SERVER_HOST}:{config.SERVER_PORT}"
    
    # Thread para abrir o navegador automaticamente
    threading.Thread(target=open_browser_delayed, args=(url,), daemon=True).start()

    run_server(port=config.SERVER_PORT)
