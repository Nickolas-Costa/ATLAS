"""
Motor de Inferência e Raciocínio Local com Dupla Perspectiva (Conservador vs Negocial) e Decisão Final
"""

import time
import re
from typing import List, Dict, Any, Tuple
import config
from core.models import Citation, AssistantResponse

class LocalLLMEngine:
    def __init__(self):
        self._llama_model = None
        self._init_llama_cpp()

    def _init_llama_cpp(self):
        try:
            gguf_files = list(config.MODELS_DIR.glob("*.gguf"))
            if gguf_files:
                from llama_cpp import Llama
                model_file = str(gguf_files[0])
                print(f"[LLMEngine] Carregando modelo GGUF local: {model_file}")
                self._llama_model = Llama(
                    model_path=model_file,
                    n_ctx=2048, # Otimizado para 4GB RAM
                    n_threads=2, # Otimizado para CPU i3
                    verbose=False
                )
        except Exception as e:
            print(f"[LLMEngine] Executando com motor analítico estruturado: {e}")

    def generate_response(self, query: str, retrieved_chunks: List[Tuple[Dict[str, Any], float]], use_llm: bool = False) -> AssistantResponse:
        start_time = time.time()

        # 1. Caso sem chunks relevantes
        if not retrieved_chunks:
            elapsed = (time.time() - start_time) * 1000
            ans = (
                "### Análise de Conformidade Atlas\n\n"
                "**1. Constatação:** Esta situação específica **não se apresenta expressamente** em nenhum dos normativos ativos cadastrados.\n\n"
                "**2. Perspectiva Conservadora (Risco & Letra da Norma):** Na ausência de previsão expressa, não há autorização automática. Recomenda-se submeter consulta formal à área gestora ou ao Comitê de Agência.\n\n"
                "**3. Perspectiva Negocial (Operacional):** Não sendo identificada vedação proibitiva explícita, verifique se a operação pode ser enquadrada por analogia aos normativos gerais de crédito ou alçadas."
            )
            dec = f"De acordo com os normativos vigentes consultados, a situação '{query}' não possui regra expressa cadastrada, recomendando-se validação junto ao comitê competente."
            return AssistantResponse(
                answer=ans,
                final_decision=dec,
                conservative_view="Ausência de regra autorizativa expressa; exige prudência.",
                business_view="Não havendo proibição explícita, verificar analogia operacional.",
                citations=[],
                confidence=0.0,
                is_grounded=False,
                query=query,
                processing_time_ms=elapsed,
                active_normatives_consulted=[]
            )

        best_score = retrieved_chunks[0][1]

        # 2. Estruturação das Citações
        citations: List[Citation] = []
        context_blocks = []
        consulted_normatives = set()

        for meta, score in retrieved_chunks:
            doc_code = meta.get("doc_code", "NORMATIVO")
            f_name = meta.get("friendly_name", doc_code)
            doc_title = meta.get("doc_title", "Documento")
            version_label = meta.get("version_label", "v1")
            eff_date = meta.get("effective_date", "")
            page_num = meta.get("page_number", 1)
            sec_title = meta.get("section_title", "Geral")
            content = meta.get("content", "")

            consulted_normatives.add(f"{f_name} [{doc_code}] ({version_label})")

            snippet = content[:220] + "..." if len(content) > 220 else content
            citations.append(Citation(
                doc_code=doc_code,
                friendly_name=f_name,
                doc_title=doc_title,
                version_label=version_label,
                effective_date=eff_date,
                page_number=page_num,
                section_title=sec_title,
                snippet=snippet,
                score=round(score, 3)
            ))

            context_blocks.append(
                f"### Fonte: [{f_name} / {doc_code}] (Versão: {version_label} | Vigência: {eff_date} | Item: {sec_title})\n"
                f"{content}\n"
            )

        full_context = "\n\n".join(context_blocks)

        # 3. Geração da Resposta com Dupla Perspectiva e Decisão Final (Rápido vs LLM)
        if use_llm and self._llama_model:
            ans, dec, cons, bus = self._generate_with_llama_cpp(query, full_context, citations[0])
        else:
            ans, dec, cons, bus = self._generate_dual_perspective_answer(query, retrieved_chunks)

        elapsed = (time.time() - start_time) * 1000

        return AssistantResponse(
            answer=ans,
            final_decision=dec,
            conservative_view=cons,
            business_view=bus,
            citations=citations,
            confidence=round(best_score, 3),
            is_grounded=True,
            query=query,
            processing_time_ms=round(elapsed, 2),
            active_normatives_consulted=list(consulted_normatives)
        )

    def _generate_dual_perspective_answer(self, query: str, chunks: List[Tuple[Dict[str, Any], float]]) -> (str, str, str, str):
        top_meta = chunks[0][0]
        f_name = top_meta.get("friendly_name", top_meta.get("doc_code", "Normativo"))
        code = top_meta.get("doc_code", "MN")
        ver = top_meta.get("version_label", "v1")
        date = top_meta.get("effective_date", "")
        sec = top_meta.get("section_title", "Regra Geral")
        page = top_meta.get("page_number", 1)
        content = top_meta.get("content", "").strip()

        # Extrair frases-chave
        sentences = [s.strip() for s in re.split(r'[\n\.]+', content) if len(s.strip()) > 15]
        key_rule = sentences[0] if sentences else content[:160]

        # Visão Conservadora (Letra estrita da norma)
        cons_view = f"A norma em {sec} estabelece formalmente os parâmetros aplicáveis. Qualquer desvio dos limites requer deliberação de alçada superior."
        
        # Visão Negocial (Operacional)
        bus_view = f"Atendidos os critérios expressos em {sec}, a operação possui respaldo para contratação e prosseguimento no fluxo."

        # Texto da Decisão Final (Pronto para copiar)
        final_decision = (
            f"De acordo com o {f_name} ({code}, {ver}, vigência {date}), "
            f"especificamente no item \"{sec}\", referente à consulta, "
            f"a regra aplicável estabelece que: {key_rule}."
        )

        # Montagem do Parecer Estruturado
        body = [
            f"### Parecer Operacional Fundamentado",
            f"",
            f"De acordo com o **{f_name}** (`{code}`, *{ver}*, vigência: **{date}**), no item **\"{sec}\"**:",
            f"",
            f"> \"{content}\"",
            f"",
            f"---",
            f"#### Análise de Perspectivas Decisórias:",
            f"- **Perspectiva Normativa Rígida (Letra da Norma):** {cons_view}",
            f"- **Perspectiva Operacional de Negócios:** {bus_view}",
        ]

        if len(chunks) > 1:
            sec_meta = chunks[1][0]
            body.append(f"")
            body.append(f"**Referência Complementar:** {sec_meta.get('friendly_name')} (Item: {sec_meta.get('section_title')}) - {sec_meta.get('content')[:180]}...")

        return "\n".join(body), final_decision, cons_view, bus_view

    def _generate_with_llama_cpp(self, query: str, context: str, top_cit: Citation) -> (str, str, str, str):
        prompt = (
            "<|im_start|>system\n"
            "Você é o Atlas, uma ferramenta de trabalho que entende documentos.\n"
            "Responda com base exclusiva nos trechos citados, indicando documento, versão e item.\n"
            "Analise a dúvida sob duas perspectivas:\n"
            "1. Perspectiva Conservadora (Gerente Rígido apegado à regra).\n"
            "2. Perspectiva Negocial (Gerente de Negócios).\n"
            "Finalize com uma 'DECISAO_FINAL:' em um parágrafo conciso iniciando com 'De acordo com o normativo...'.<|im_end|>\n"
            "<|im_start|>user\n"
            f"Contexto:\n{context}\n\n"
            f"Pergunta: {query}<|im_end|>\n"
            "<|im_start|>assistant\n"
        )
        try:
            output = self._llama_model(
                prompt,
                max_tokens=600,
                temperature=0.1,
                stop=["<|im_end|>"]
            )
            raw_text = output["choices"][0]["text"].strip()
            dec_match = re.search(r'DECISAO_FINAL:\s*(.*)', raw_text, re.DOTALL)
            dec_text = dec_match.group(1).strip() if dec_match else f"De acordo com {top_cit.friendly_name} ({top_cit.doc_code}), a regra vigente se aplica conforme fundamentação."
            return raw_text, dec_text, "Análise normativa restrita.", "Viabilidade conforme regras vigentes."
        except Exception as e:
            return f"Erro: {e}", "Erro na geração", "", ""
