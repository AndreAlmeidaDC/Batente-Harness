# TRACE: 008-alta-coesao-baixo-acoplamento | SSE streaming chat | sha256:bf771be8
"""Streaming SSE — respostas em tempo real para o chat.

Fornece streaming de respostas LLM via Server-Sent Events (SSE)
usando threading + queue para compatibilidade com WSGI.

Uso:
    # Na view:
    from interface_no_code.streaming import consumir_stream, formatar_evento

    queue = Queue()
    t = threading.Thread(target=produtor, args=(queue, sessao, msg))
    t.start()
    return StreamingHttpResponse(consumir_stream(queue), content_type='text/event-stream')
"""

import json
import logging
import queue
import threading
from typing import Generator

logger = logging.getLogger(__name__)

# Eventos SSE válidos
EVENTOS_VALIDOS = {"token", "step_start", "step_end", "tool_call", "tool_result", "error", "done"}


def formatar_evento(tipo: str, dados: dict) -> str:
    """Formata um evento SSE.

    Args:
        tipo: Tipo do evento (token, done, error, etc.)
        dados: Dados do evento

    Returns:
        String no formato SSE: 'data: {json}\n\n'
    """
    payload = {"tipo": tipo, **dados}
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


class ProdutorStream:
    """Produtor de eventos stream.

    Executa em thread separada e coloca eventos na queue.
    """

    def __init__(self, queue_saida: queue.Queue):
        """Inicializa o produtor.

        Args:
            queue_saida: Queue para enviar eventos
        """
        self._queue = queue_saida
        self._parar = threading.Event()

    def finalizar(self):
        """Envia evento de fim e encerra."""
        evento = formatar_evento("done", {"resultado": "Concluído"})
        self._queue.put(evento)
        self._queue.put(None)  # Sinal de fim

    def enviar_token(self, conteudo: str):
        """Envia um token.

        Args:
            conteudo: Conteúdo do token
        """
        evento = formatar_evento("token", {"conteudo": conteudo})
        self._queue.put(evento)

    def enviar_erro(self, mensagem: str):
        """Envia um erro.

        Args:
            mensagem: Descrição do erro
        """
        evento = formatar_evento("error", {"mensagem": mensagem})
        self._queue.put(evento)
        self._queue.put(None)

    def enviar_step(self, tipo: str, dados: dict):
        """Envia evento de step.

        Args:
            tipo: 'step_start' ou 'step_end'
            dados: Dados do step
        """
        evento = formatar_evento(tipo, dados)
        self._queue.put(evento)


def consumir_stream(
    q: queue.Queue,
    timeout: float = 300.0,
) -> Generator[str, None, None]:
    """Consome eventos de uma queue e gera strings SSE.

    Args:
        q: Queue com eventos
        timeout: Timeout em segundos (padrão: 300)

    Yields:
        Strings no formato SSE
    """
    while True:
        try:
            evento = q.get(timeout=timeout)
            if evento is None:
                break
            yield evento
        except queue.Empty:
            break


class ControleRateLimit:
    """Controle de rate limiting por tenant."""

    def __init__(self, limite: int = 5):
        """Inicializa o controle.

        Args:
            limite: Máximo de streams simultâneos por tenant
        """
        self._limite = limite
        self._contadores: dict[str, int] = {}
        self._lock = threading.Lock()

    def pode_abrir(self, tenant_id: str) -> bool:
        """Verifica se pode abrir um novo stream.

        Args:
            tenant_id: ID do tenant

        Returns:
            True se pode abrir
        """
        with self._lock:
            atual = self._contadores.get(tenant_id, 0)
            return atual < self._limite

    def registrar_abertura(self, tenant_id: str) -> None:
        """Registra abertura de stream.

        Args:
            tenant_id: ID do tenant
        """
        with self._lock:
            self._contadores[tenant_id] = self._contadores.get(tenant_id, 0) + 1

    def registrar_fechamento(self, tenant_id: str) -> None:
        """Registra fechamento de stream.

        Args:
            tenant_id: ID do tenant
        """
        with self._lock:
            atual = self._contadores.get(tenant_id, 0)
            if atual > 0:
                self._contadores[tenant_id] = atual - 1


# Instância global de rate limiting
_controle_rate = ControleRateLimit()
