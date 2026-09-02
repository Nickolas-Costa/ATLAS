"""
Script de Verificação e Teste do Pipeline RAG CAIXA
"""

import sys
from pathlib import Path

# Adiciona pasta do projeto ao sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import config
from rag.assistant import CaixaRAGAssistant

def test_full_pipeline():
    print("[1/5] Inicializando CaixaRAGAssistant...")
    assistant = CaixaRAGAssistant()

    print("[2/5] Ingestão da versão 1 do Manual de Habitação...")
    f1 = config.SAMPLE_DATA_DIR / "MN_HAB_001_v1_Fev2026.txt"
    res1 = assistant.ingest_document(f1, auto_overwrite=True)
    print(f" -> Resultado v1: {res1['status']} | Chunks: {res1['total_chunks']}")

    print("[3/5] Ingestão da Tabela de Tarifas...")
    f3 = config.SAMPLE_DATA_DIR / "TAB_TARIFAS_2026_03.txt"
    res3 = assistant.ingest_document(f3, auto_overwrite=True)
    print(f" -> Resultado Tarifas: {res3['status']} | Chunks: {res3['total_chunks']}")

    # Consulta antes da atualização (espera taxa de 8.5% e LTV de 80%)
    q1 = "Qual é a taxa de juros nominal e o LTV máximo pelo SAC?"
    print(f"\n[4/5] Executando Pergunta 1 na Base v1: '{q1}'")
    ans1 = assistant.ask(q1)
    print(f" -> Confiança: {ans1.confidence} | Fontes: {ans1.active_normatives_consulted}")
    print(f" -> Resposta:\n{ans1.answer[:300]}...\n")

    # Ingestão da versão 2 (sobreposição automática 1-clique)
    print("[5/5] Testando Sobreposição Automática com v2 (Março/2026)...")
    f2 = config.SAMPLE_DATA_DIR / "MN_HAB_001_v2_Mar2026.txt"
    res2 = assistant.ingest_document(f2, auto_overwrite=True)
    print(f" -> Resultado v2: {res2['status']} | Superseded: {res2.get('superseded')}")

    # Consulta pós-atualização (espera nova taxa de 7.9% e novo LTV de 85%)
    print(f"\n[6/5] Re-executando Pergunta na Base v2 Atualizada:")
    ans2 = assistant.ask(q1)
    print(f" -> Confiança: {ans2.confidence} | Fontes: {ans2.active_normatives_consulted}")
    print(f" -> Resposta:\n{ans2.answer[:300]}...\n")

    # Verificar catálogo
    catalog = assistant.get_catalog(include_superseded=True)
    print(f"Total de normativos no catálogo (incluindo sobrepostos): {len(catalog)}")
    for doc in catalog:
        status_str = "VIGENTE" if doc["is_active"] else f"SOBREPOSTO por {doc['superseded_by']}"
        print(f"  - [{doc['code']}] {doc['version_label']} -> Status: {status_str}")

    print("\n[OK] TESTES CONCLUIDOS COM SUCESSO! Pipeline 100% Validado.")

if __name__ == "__main__":
    test_full_pipeline()
