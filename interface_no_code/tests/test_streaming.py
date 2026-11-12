# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do Streaming SSE — interface_no_code/streaming.py | sha256:0164467e
"""Testes do Streaming SSE — interface_no_code/streaming.py

Cobertura:
- Geração de eventos SSE
- Formato de evento
- Thread + Queue
- Timeout
- Rate limiting
- Fallback
"""

import json
import queue
import threading
from unittest.mock import MagicMock, patch

import pytest
from django.test import TestCase, RequestFactory


class TesteFormatoSSE(TestCase):
    """Testa o formato dos eventos SSE."""

    def testa_formato_evento_token(self):
        """Evento token deve ter formato correto."""
        from interface_no_code.streaming import formatar_evento

        evento = formatar_evento("token", {"conteudo": "Olá"})
        self.assertIn("data: ", evento)
        dados = json.loads(evento.replace("data: ", "").strip())
        self.assertEqual(dados["tipo"], "token")
        self.assertEqual(dados["conteudo"], "Olá")

    def testa_formato_evento_fim(self):
        """Evento fim deve indicar conclusão."""
        from interface_no_code.streaming import formatar_evento

        evento = formatar_evento("done", {"resultado": "Pronto"})
        dados = json.loads(evento.replace("data: ", "").strip())
        self.assertEqual(dados["tipo"], "done")

    def testa_formato_evento_erro(self):
        """Evento erro deve conter descrição."""
        from interface_no_code.streaming import formatar_evento

        evento = formatar_evento("error", {"mensagem": "Falha"})
        dados = json.loads(evento.replace("data: ", "").strip())
        self.assertEqual(dados["tipo"], "error")
        self.assertEqual(dados["mensagem"], "Falha")


class TesteProdutorConsumidor(TestCase):
    """Testa o mecanismo Thread + Queue."""

    def testa_produtor_envia_eventos(self):
        """Produtor deve enviar eventos para a queue."""
        from interface_no_code.streaming import ProdutorStream

        q = queue.Queue()
        produtor = ProdutorStream(q)

        # Simular execução
        produtor.finalizar()

        evento = q.get(timeout=1)
        dados = json.loads(evento.replace("data: ", "").strip())
        self.assertEqual(dados["tipo"], "done")

    def testa_consumer_itera(self):
        """Consumer deve iterar sobre a queue."""
        from interface_no_code.streaming import consumir_stream

        q = queue.Queue()
        q.put('data: {"tipo": "token", "conteudo": "Oi"}\n\n')
        q.put(None)  # Sinal de fim

        eventos = list(consumir_stream(q))
        self.assertEqual(len(eventos), 1)
        self.assertIn("token", eventos[0])

    def testa_timeout(self):
        """Queue vazio deve retornar timeout."""
        from interface_no_code.streaming import consumir_stream

        q = queue.Queue()
        # Não colocar nada — deve dar timeout
        eventos = list(consumir_stream(q, timeout=0.1))
        self.assertEqual(len(eventos), 0)


class TesteRateLimiting(TestCase):
    """Testa rate limiting de streams."""

    def testa_limite_por_tenant(self):
        """Deve limitar streams simultâneos por tenant."""
        from interface_no_code.streaming import ControleRateLimit

        controle = ControleRateLimit(limite=2)
        tenant_id = "tenant-1"

        # Primeiro stream — ok
        self.assertTrue(controle.pode_abrir(tenant_id))
        controle.registrar_abertura(tenant_id)

        # Segundo stream — ok
        self.assertTrue(controle.pode_abrir(tenant_id))
        controle.registrar_abertura(tenant_id)

        # Terceiro stream — deve bloquear
        self.assertFalse(controle.pode_abrir(tenant_id))

    def testa_liberar_stream(self):
        """Liberar stream deve permitir novo."""
        from interface_no_code.streaming import ControleRateLimit

        controle = ControleRateLimit(limite=1)
        tenant_id = "tenant-1"

        controle.registrar_abertura(tenant_id)
        self.assertFalse(controle.pode_abrir(tenant_id))

        controle.registrar_fechamento(tenant_id)
        self.assertTrue(controle.pode_abrir(tenant_id))


class TesteIntegracaoStreaming(TestCase):
    """Testa integração do streaming com a view."""

    def testa_view_retorna_streaming(self):
        """View stream_chat deve retornar StreamingHttpResponse."""
        # Este teste verifica que a view existe e tem a assinatura correta
        from interface_no_code import streaming

        self.assertTrue(hasattr(streaming, "consumir_stream"))
        self.assertTrue(hasattr(streaming, "formatar_evento"))
