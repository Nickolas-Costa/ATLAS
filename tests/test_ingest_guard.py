"""Proteções contra travamento na ingestão: chunker, limite de tempo, ociosidade e trava."""

import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
import server
from core.jobguard import JobAborted, checkpoint, guard
from core.models import DocumentMetadata
from rag.chunker import NormativeChunker
from tests import test_app_flows as _flows


def _meta():
    return DocumentMetadata(
        doc_id="d", code="C", friendly_name="F", title="T", category="X", version=1,
        version_label="v1", effective_date="", filename="a.doc", file_path="a.doc",
        file_type=".doc", is_active=True, total_pages=1,
    )


# Formato que travava em 35%: quebra de linha logo no início e, depois, uma
# linha de tabela Word ("célula | célula") longa, sem ponto final.
TABLE_ROW = " | ".join(f"Campo {i} valor de referencia sem ponto final" for i in range(80))
PATHOLOGICAL = "x" * 700 + "\nItem 1\n" + TABLE_ROW + "\n" + TABLE_ROW


class ChunkerTerminationTests(unittest.TestCase):
    def test_linha_de_tabela_longa_nao_trava(self):
        started = time.monotonic()
        chunks = NormativeChunker().chunk_document(
            _meta(), {"pages": [{"page_number": 1, "text": PATHOLOGICAL}]}
        )
        self.assertLess(time.monotonic() - started, 2)
        self.assertTrue(all(len(c.content) <= config.CHUNK_SIZE for c in chunks))
        # Cobertura: o fim do texto está no último trecho.
        self.assertIn(PATHOLOGICAL.strip()[-30:], chunks[-1].content)
        # Sem explosão: no máximo ~1 trecho a cada (metade da janela - sobreposição).
        step = config.CHUNK_SIZE // 2 - config.CHUNK_OVERLAP
        self.assertLessEqual(len(chunks), len(PATHOLOGICAL) // step + 2)

    def test_texto_sem_nenhum_separador(self):
        chunks = NormativeChunker().chunk_document(
            _meta(), {"pages": [{"page_number": 1, "text": "a" * 5000}]}
        )
        self.assertTrue(chunks)
        self.assertTrue(all(len(c.content) <= config.CHUNK_SIZE for c in chunks))

    def test_limite_de_trechos_por_documento(self):
        with mock.patch.object(config, "MAX_CHUNKS_PER_DOCUMENT", 3):
            with self.assertRaises(ValueError):
                NormativeChunker().chunk_document(
                    _meta(), {"pages": [{"page_number": 1, "text": PATHOLOGICAL}]}
                )


class JobGuardTests(unittest.TestCase):
    def test_fora_do_guard_nao_faz_nada(self):
        checkpoint()

    def test_tempo_limite_interrompe(self):
        with guard(0):
            time.sleep(0.01)
            with self.assertRaises(JobAborted):
                checkpoint()
        checkpoint()  # guard restaurado

    def test_motivo_do_callback_interrompe(self):
        with guard(60, lambda: "Processamento cancelado pelo usuário"):
            with self.assertRaisesRegex(JobAborted, "cancelado"):
                checkpoint()


class UploadJobWatchdogTests(unittest.TestCase):
    def test_tarefa_ociosa_e_encerrada(self):
        job_id = server.UploadJobManager.create_job()
        with server.JOBS_LOCK:
            server.UPLOAD_JOBS[job_id]["_heartbeat"] -= config.INGEST_IDLE_SECONDS + 1
        job = server.UploadJobManager.get_job(job_id)
        self.assertEqual(job["status"], "failed")
        self.assertNotIn("_heartbeat", job)
        # A thread presa recebe o motivo no próximo checkpoint.
        self.assertTrue(server.UploadJobManager.heartbeat(job_id))

    def test_tarefa_ativa_continua(self):
        job_id = server.UploadJobManager.create_job()
        self.assertIsNone(server.UploadJobManager.heartbeat(job_id))
        self.assertEqual(server.UploadJobManager.get_job(job_id)["status"], "processing")


class IngestServerTests(unittest.TestCase):
    setUp = _flows.AtlasFlowTests.setUp
    api = _flows.AtlasFlowTests.api

    def test_documento_com_tabela_longa_e_indexado(self):
        status, body = self.api("POST", "/api/upload-category", {
            "friendly_name": "Tabela Longa", "code": "TAB_LONGA", "content": PATHOLOGICAL,
        })
        self.assertEqual(status, 200, body)
        self.assertEqual(body["status"], "success")

    def test_segundo_envio_simultaneo_e_recusado(self):
        self.assertTrue(server.INGEST_LOCK.acquire(blocking=False))
        try:
            status, body = self.api("POST", "/api/upload-category", {
                "friendly_name": "Outro", "code": "OUTRO", "content": "Texto de teste.",
            })
        finally:
            server.INGEST_LOCK.release()
        self.assertEqual(status, 409)
        self.assertIn("em processamento", body)

    def test_trava_e_liberada_apos_falha(self):
        status, _ = self.api("POST", "/api/upload-category", {
            "friendly_name": "Ruim", "code": "RUIM", "filename": "x.pdf",
            "content_b64": "JVBERi0xLjQKbGl4bw==",  # "%PDF-1.4 lixo"
        })
        self.assertEqual(status, 400)
        self.assertFalse(server.INGEST_LOCK.locked())


if __name__ == "__main__":
    unittest.main()
