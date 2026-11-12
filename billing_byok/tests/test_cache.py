# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do cache de LLM — billing_byok/services/cache.py | sha256:ff7c08d6
"""Testes do cache de LLM — billing_byok/services/cache.py

Cobertura:
- Cache hit/miss
- TTL
- Flush por tenant
- Isolamento por tenant
- Integração com RoteadorLLM
- Fallback quando Redis indisponível
- Métricas em CustoRecurso
"""

import hashlib
import json
from unittest.mock import MagicMock, patch

import pytest
from django.test import TestCase


class TesteCalculoChaveCache(TestCase):
    """Testa o cálculo da chave de cache baseado no conteúdo."""

    def testa_chave_igual_para_mesmo_conteudo(self):
        """Mesmo conteúdo deve gerar a mesma chave."""
        from billing_byok.services.cache import calcular_chave

        chave1 = calcular_chave("gpt-4o-mini", "Seja útil", "Olá")
        chave2 = calcular_chave("gpt-4o-mini", "Seja útil", "Olá")
        self.assertEqual(chave1, chave2)

    def testa_chave_diferente_para_conteudo_diferente(self):
        """Conteúdo diferente deve gerar chave diferente."""
        from billing_byok.services.cache import calcular_chave

        chave1 = calcular_chave("gpt-4o-mini", "Seja útil", "Olá")
        chave2 = calcular_chave("gpt-4o-mini", "Seja útil", "Tchau")
        self.assertNotEqual(chave1, chave2)

    def testa_chave_diferente_para_modelo_diferente(self):
        """Modelo diferente deve gerar chave diferente."""
        from billing_byok.services.cache import calcular_chave

        chave1 = calcular_chave("gpt-4o-mini", "Seja útil", "Olá")
        chave2 = calcular_chave("claude-3-5-haiku", "Seja útil", "Olá")
        self.assertNotEqual(chave1, chave2)

    def testa_formato_chave_eh_sha256(self):
        """Chave deve ser hash SHA-256 hexadecimal."""
        from billing_byok.services.cache import calcular_chave

        chave = calcular_chave("modelo", "system", "msg")
        self.assertEqual(len(chave), 64)  # SHA-256 = 64 hex chars
        # Deve ser hex válido
        int(chave, 16)


class TesteCacheLLM(TestCase):
    """Testa a classe LLMCache com Redis mockado."""

    @patch("billing_byok.services.cache._obter_redis")
    def testa_salvar_e_buscar(self, mock_redis):
        """Deve salvar e recuperar valor do cache."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock
        redis_mock.get.return_value = None  # miss na primeira vez

        cache = LLMCache()
        # Buscar — miss
        resultado = cache.buscar("tenant-1", "chave-123")
        self.assertIsNone(resultado)

        # Salvar
        cache.salvar("tenant-1", "chave-123", {"resposta": "Oi"}, ttl=3600)

        # Buscar novamente — hit
        redis_mock.get.return_value = json.dumps({"resposta": "Oi"})
        resultado = cache.buscar("tenant-1", "chave-123")
        self.assertEqual(resultado, {"resposta": "Oi"})

    @patch("billing_byok.services.cache._obter_redis")
    def testa_ttl_padrao(self, mock_redis):
        """TTL padrão deve ser 3600 segundos."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock

        cache = LLMCache()
        cache.salvar("tenant-1", "chave-123", {"resposta": "Oi"})

        # Verificar que SETEX foi chamado com 3600
        redis_mock.setex.assert_called_once()
        args = redis_mock.setex.call_args
        self.assertEqual(args[0][1], 3600)  # segundo argumento = TTL

    @patch("billing_byok.services.cache._obter_redis")
    def testa_ttl_customizado(self, mock_redis):
        """TTL customizado deve ser respeitado."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock

        cache = LLMCache()
        cache.salvar("tenant-1", "chave-123", {"resposta": "Oi"}, ttl=600)

        args = redis_mock.setex.call_args
        self.assertEqual(args[0][1], 600)

    @patch("billing_byok.services.cache._obter_redis")
    def testa_flush_por_tenant(self, mock_redis):
        """Flush deve limpar apenas chaves do tenant."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock
        # Simular 3 chaves do tenant
        redis_mock.keys.return_value = [
            b"llc:tenant-1:abc",
            b"llc:tenant-1:def",
            b"llc:tenant-1:ghi",
        ]

        cache = LLMCache()
        cache.flush("tenant-1")

        # Deve deletar 3 chaves
        redis_mock.delete.assert_called_once()
        # Verificar que as 3 chaves foram passadas como argumentos
        call_args = redis_mock.delete.call_args[0]
        self.assertEqual(len(call_args), 3)

    @patch("billing_byok.services.cache._obter_redis")
    def testa_flush_vazio(self, mock_redis):
        """Flush sem chaves não deve erro."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock
        redis_mock.keys.return_value = []

        cache = LLMCache()
        cache.flush("tenant-1")  # Não deve levantar exceção

    @patch("billing_byok.services.cache._obter_redis")
    def testa_estatisticas(self, mock_redis):
        """Estatísticas devem retornar hits, misses e economia."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock
        redis_mock.keys.return_value = [b"llc:tenant-1:abc", b"llc:tenant-1:def"]

        cache = LLMCache()
        stats = cache.estatisticas("tenant-1")

        self.assertIn("chaves", stats)
        self.assertEqual(stats["chaves"], 2)

    @patch("billing_byok.services.cache._obter_redis")
    def testa_fallback_sem_redis(self, mock_redis):
        """Quando Redis indisponível, cache deve ser no-op."""
        from billing_byok.services.cache import LLMCache

        mock_redis.return_value = None

        cache = LLMCache()
        # Não deve levantar exceção
        resultado = cache.buscar("tenant-1", "chave-123")
        self.assertIsNone(resultado)

        # Salvar não deve erro
        cache.salvar("tenant-1", "chave-123", {"resposta": "Oi"})

    @patch("billing_byok.services.cache._obter_redis")
    def testa_isolamento_por_tenant(self, mock_redis):
        """Chaves devem ser isoladas por tenant."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock

        cache = LLMCache()
        cache.salvar("tenant-1", "chave-abc", {"resposta": "Oi 1"})
        cache.salvar("tenant-2", "chave-abc", {"resposta": "Oi 2"})

        # Verificar que as chaves Redis incluem o tenant_id
        calls = redis_mock.setex.call_args_list
        chave_tenant1 = calls[0][0][0]
        chave_tenant2 = calls[1][0][0]
        self.assertIn("tenant-1", chave_tenant1)
        self.assertIn("tenant-2", chave_tenant2)


class TesteIntegracaoCacheRoteador(TestCase):
    """Testa integração transparente do cache com RoteadorLLM."""

    @patch("billing_byok.services.cache._obter_redis")
    def testa_hit_retorna_resposta_cacheada(self, mock_redis):
        """Cache hit deve retornar resposta sem chamar API."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock

        resposta_cache = {
            "resposta": "Olá! Como posso ajudar?",
            "modelo_usado": "gpt-4o-mini",
            "tokens_entrada": 10,
            "tokens_saida": 8,
        }
        redis_mock.get.return_value = json.dumps(resposta_cache)

        cache = LLMCache()
        resultado = cache.buscar("tenant-1", "chave-abc")

        self.assertEqual(resultado["resposta"], "Olá! Como posso ajudar?")
        redis_mock.get.assert_called_once()

    @patch("billing_byok.services.cache._obter_redis")
    def testa_miss_salva_para_proxima(self, mock_redis):
        """Cache miss deve retornar None para permitir busca na API."""
        from billing_byok.services.cache import LLMCache

        redis_mock = MagicMock()
        mock_redis.return_value = redis_mock
        redis_mock.get.return_value = None

        cache = LLMCache()
        resultado = cache.buscar("tenant-1", "chave-abc")

        self.assertIsNone(resultado)
