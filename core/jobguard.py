"""
Proteção de tarefas longas (ingestão e conversão de documentos).

O trabalho pesado chama `checkpoint()` dentro dos laços. Fora de um `guard()`
a chamada não faz nada; dentro dele, interrompe a tarefa com `JobAborted`
quando o tempo total estoura ou quando `on_checkpoint` informa um motivo
(cancelamento pelo usuário, tarefa encerrada por ociosidade).

Threads não podem ser mortas em Python: o encerramento é cooperativo.
"""

import threading
import time
from contextlib import contextmanager
from typing import Callable, Optional


class JobAborted(RuntimeError):
    """Tarefa interrompida por tempo limite ou cancelamento."""


_local = threading.local()


@contextmanager
def guard(max_seconds: float, on_checkpoint: Optional[Callable[[], Optional[str]]] = None):
    previous = (getattr(_local, "deadline", None), getattr(_local, "on_checkpoint", None))
    _local.deadline = time.monotonic() + max_seconds
    _local.max_seconds = max_seconds
    _local.on_checkpoint = on_checkpoint
    try:
        yield
    finally:
        _local.deadline, _local.on_checkpoint = previous


def checkpoint() -> None:
    deadline = getattr(_local, "deadline", None)
    if deadline is None:
        return
    if time.monotonic() > deadline:
        raise JobAborted(
            f"Tempo limite de {int(_local.max_seconds)}s excedido ao processar o documento. "
            "Divida o arquivo em partes menores ou salve-o como .docx/.pdf e tente novamente."
        )
    callback = _local.on_checkpoint
    if callback is not None:
        reason = callback()
        if reason:
            raise JobAborted(reason)
