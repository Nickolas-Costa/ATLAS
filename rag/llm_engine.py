"""
Motor de Inferência e Raciocínio Local com Dupla Perspectiva (Conservador vs Negocial) e Decisão Final
"""

import time
import re
import math
from typing import List, Dict, Any, Tuple
import config
from core.models import Citation, AssistantResponse

class LocalLLMEngine:
    def __init__(self):
        self._llama_model = None
        self._init_llama_cpp()

    def _init_llama_cpp(self):
        self.get_model()

    def get_model(self):
        """Retorna o modelo GGUF carregado; tenta carregar dinamicamente se novos arquivos surgirem."""
        if self._llama_model is not None:
            return self._llama_model

        try:
            gguf_files = config.get_gguf_models()
            if gguf_files:
                from llama_cpp import Llama
                import os

                model_file = str(gguf_files[0])
                print(f"[LLMEngine] Carregando modelo GGUF local: {model_file}")
                threads = min(4, max(2, (os.cpu_count() or 2) - 1))
                self._llama_model = Llama(
                    model_path=model_file,
                    n_ctx=2048,  # Otimizado para 4GB RAM
                    n_threads=threads,
                    verbose=False,
                )
        except Exception as e:
            print(f"[LLMEngine] Motor analítico estruturado ativo (sem GGUF ou falha ao carregar): {e}")
            self._llama_model = None

        return self._llama_model

    def is_available(self) -> bool:
        return self.get_model() is not None

    def generate_response(self, query: str, retrieved_chunks: List[Tuple[Dict[str, Any], float]], use_llm: bool = False) -> AssistantResponse:
        start_time = time.time()
        threshold = getattr(config, "SIMILARITY_THRESHOLD", 0.35)
        retrieved_chunks = [
            (meta, max(0.0, min(1.0, float(score))))
            for meta, score in retrieved_chunks
            if isinstance(meta, dict)
            and isinstance(score, (int, float))
            and math.isfinite(score)
            and score >= threshold
            and isinstance(meta.get("content"), str)
            and meta["content"].strip()
        ]

        # 1. Caso sem chunks relevantes
        if not retrieved_chunks:
            elapsed = (time.time() - start_time) * 1000
            ans = (
                "### Análise de Conformidade Atlas\n\n"
                "Não foram recuperados trechos com similaridade suficiente para fundamentar uma resposta. "
                "Isso não demonstra autorização, proibição ou ausência de regra nos documentos cadastrados."
            )
            dec = "Evidência documental insuficiente para emitir conclusão sobre a consulta."
            return AssistantResponse(
                answer=ans,
                final_decision=dec,
                conservative_view="Sem trecho recuperado, não é possível afirmar a regra aplicável.",
                business_view="Sem trecho recuperado, não é possível inferir viabilidade operacional.",
                citations=[],
                confidence=0.0,
                is_grounded=False,
                query=query,
                processing_time_ms=elapsed,
                active_normatives_consulted=[]
            )

        best_score = max(0.0, min(1.0, retrieved_chunks[0][1]))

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
                score=round(max(0.0, min(1.0, score)), 3),
                chunk_id=meta.get("chunk_id", "")
            ))

            context_blocks.append(
                f"### Fonte: [{f_name} / {doc_code}] (Versão: {version_label} | Vigência: {eff_date} | Item: {sec_title})\n"
                f"{content}\n"
            )

        full_context = "\n\n".join(context_blocks)

        # 3. Geração da Resposta com Dupla Perspectiva e Decisão Final (Rápido vs LLM)
        model = self.get_model()
        if use_llm and model is not None:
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

        # No modo extrativo, não acrescente autorização, vedação ou alçada ausente da fonte.
        cons_view = f"O trecho recuperado do item {sec} informa: {key_rule}."
        bus_view = "O trecho deve ser aplicado literalmente; ele não sustenta conclusões operacionais adicionais."

        # Texto da Decisão Final (Pronto para copiar)
        final_decision = (
            f"De acordo com o {f_name} ({code}, {ver}, vigência {date}), "
            f"o item \"{sec}\" contém o seguinte trecho relacionado à consulta: {key_rule}."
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
        # Uma única mensagem de usuário: alguns modelos (Gemma) não aceitam o papel "system".
        # create_chat_completion aplica o formato de conversa do próprio .gguf; os marcadores
        # ChatML fixos de antes não paravam modelos de outra família e a resposta entrava em laço.
        messages = [{"role": "user", "content": MASTER_PROMPT + f"\n\nTrechos:\n{context}\n\nPergunta: {query}"}]
        try:
            output = self._llama_model.create_chat_completion(
                messages=messages,
                max_tokens=450,
                temperature=0.2,
                repeat_penalty=1.15,
            )
            answer, decision = clean_llm_output(output["choices"][0]["message"]["content"] or "")
            return answer, decision, "Análise limitada aos trechos citados.", "Sem inferência além dos trechos citados."
        except Exception as e:
            return f"Falha na geração local: {e}", "Não foi possível gerar uma conclusão.", "", ""


MASTER_PROMPT = (
    "Você é o Atlas, assistente de quem trabalha com normas e manuais.\n"
    "Regras:\n"
    "- Use só os trechos abaixo. Cite documento e item de onde tirou cada regra.\n"
    "- Seja breve: comece pela resposta direta em 1 a 3 frases. Só detalhe em tópicos se a pergunta "
    "tiver várias partes ou condições.\n"
    "- Se for uma dúvida de entendimento, explique em palavras simples e, quando ajudar, use uma comparação do dia a dia.\n"
    "- Se os trechos não respondem, diga isso numa frase. Não conclua autorização, proibição, alçada ou "
    "viabilidade que não esteja escrita nos trechos.\n"
    "- Termine com uma única linha começando por 'DECISAO_FINAL:' com a conclusão em uma frase, "
    "iniciando por 'De acordo com o normativo'. Não repita essa linha."
)


def _dedupe_lines(text: str) -> str:
    seen, out = set(), []
    for line in text.splitlines():
        key = line.strip().lower()
        if key and key in seen:
            continue  # linha repetida = laço do modelo
        seen.add(key)
        out.append(line.rstrip())
    return "\n".join(out).strip()


def clean_llm_output(raw: str) -> Tuple[str, str]:
    """Separa resposta e decisão final e corta laços de repetição do modelo."""
    head, sep, tail = raw.replace("**DECISAO_FINAL**", "DECISAO_FINAL").partition("DECISAO_FINAL")
    tail = _dedupe_lines(tail.lstrip(":* \n"))
    decision = tail.split("\n")[0].strip() if sep else ""
    if decision.endswith("..."):
        decision = ""  # frase cortada/genérica ("De acordo com o normativo...")
    # Modelos pequenos às vezes começam pela decisão: ela vira a própria resposta.
    answer = _dedupe_lines(head) or tail or "O modelo não produziu uma resposta."
    return answer, decision or "O modelo não produziu uma decisão final explicitamente fundamentada."
