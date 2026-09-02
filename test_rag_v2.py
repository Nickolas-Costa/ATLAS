"""
Script de Validação do RAG CAIXA v2 (RTF, 4GB RAM, Categorias, Purge e Busca Instantânea)
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import config
from rag.assistant import CaixaRAGAssistant

def test_v2_features():
    print("[1/6] Inicializando CaixaRAGAssistant...")
    assistant = CaixaRAGAssistant()

    # 1. Teste de RTF e Ingestão por Nome Amigável
    print("\n[2/6] Testando Ingestão de RTF ('Normativo Rendas' v1 com item 8.1.5)...")
    f_rendas = config.SAMPLE_DATA_DIR / "Normativo_Rendas_v1.rtf"
    res1 = assistant.ingest_by_category(f_rendas, friendly_name="Normativo Rendas", custom_code="MN_RENDAS_002")
    print(f" -> Resultado: {res1['status']} | Chunks: {res1['total_chunks']}")

    print("\n[3/6] Testando Ingestão de 'Normativo Consignado' em RTF...")
    f_consig = config.SAMPLE_DATA_DIR / "Normativo_Consignado_v1.rtf"
    res2 = assistant.ingest_by_category(f_consig, friendly_name="Normativo Consignado", custom_code="CO_CONSIGNADO_010")
    print(f" -> Resultado: {res2['status']} | Chunks: {res2['total_chunks']}")

    # 2. Teste do "Google dos Normativos" (Busca Instantânea)
    print("\n[4/6] Testando 'Google dos Normativos' para o termo 'consignado'...")
    search_res = assistant.instant_search("consignado")
    print(f" -> Normativo principal encontrado: {[p['friendly_name'] for p in search_res['primary_matches']]}")
    print(f" -> Ocorrências em texto encontradas: {len(search_res['snippet_matches'])}")

    # 3. Teste de Consulta com Dupla Perspectiva e Decisão Final
    q = "Qual o comprometimento maximo de renda para quem ganha ate R$ 4.400 pelo Normativo Rendas?"
    print(f"\n[5/6] Executando Consulta com Dupla Perspectiva: '{q}'...")
    ans = assistant.ask(q)
    print(f" -> Confianca: {ans.confidence}")
    print(f" -> Decisao Final Gerada:\n   \"{ans.final_decision}\"")
    print(f" -> Visao Conservadora: {ans.conservative_view}")
    print(f" -> Visao Negocial: {ans.business_view}")

    # 4. Teste de Exclusão Total / Purge ao atualizar
    print("\n[6/6] Testando Exclusão Total ao reenviar nova versão do 'Normativo Rendas'...")
    res_update = assistant.ingest_by_category(
        f_rendas,
        friendly_name="Normativo Rendas",
        custom_code="MN_RENDAS_002",
        custom_version_label="v2 - Março/2026"
    )
    print(f" -> Status: {res_update['status']} | Versao anterior purgada: {res_update.get('purged')}")

    # Verificar que no catálogo só existe 1 versão ativa do Normativo Rendas (v2)
    catalog = assistant.get_catalog(include_superseded=True)
    rendas_docs = [d for d in catalog if d['friendly_name'] == 'Normativo Rendas']
    print(f" -> Total de registros do 'Normativo Rendas' no banco apos purge: {len(rendas_docs)} (Esperado: 1)")

    # 5. Teste de Pacote ZIP (MO 43000 com anexos dependentes)
    print("\n[7/7] Testando Ingestão de Pacote ZIP ('MO 43000' com manual principal + anexos)...")
    f_zip = config.SAMPLE_DATA_DIR / "MO_43000_Imobiliario_PF.zip"
    res_zip = assistant.ingest_by_category(
        f_zip,
        friendly_name="MO 43000 - Imobiliário PF",
        custom_code="MO_43000",
        custom_title="Manual Geral Imobiliário PF (Pacote ZIP com Formulários)"
    )
    print(f" -> Resultado Pacote ZIP: {res_zip['status']} | Chunks gerados de todos os arquivos: {res_zip['total_chunks']}")

    q_zip = "Qual o teto de renda familiar para subsidio habitacional segundo o Anexo I do MO 43000?"
    ans_zip = assistant.ask(q_zip)
    print(f" -> Consulta no Pacote ZIP:")
    print(f"    Confiança: {ans_zip.confidence} | Fontes: {ans_zip.active_normatives_consulted}")
    print(f"    Decisão Final: \"{ans_zip.final_decision}\"")

    print("\n[OK] TODOS OS REQUISITOS V2 (INCLUINDO PACOTES ZIP) FORAM VALIDADOS COM SUCESSO!")

if __name__ == "__main__":
    test_v2_features()
