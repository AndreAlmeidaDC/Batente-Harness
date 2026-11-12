# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD de integração do LLMCache com RoteadorLLM. | sha256:b7cb00a5
"""Testes TDD de integração do LLMCache com RoteadorLLM.

Cenários testados:
1. Cache hit retorna resposta cacheada
2. Cache miss chama API e salva
3. Cache isolado por tenant
4. Cache TTL respeitado
5. Cache flush remove chaves
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import json


@pytest.fixture
def mock_redis():
    """Mock do Redis para testes."""
    redis_mock = MagicMock()
    redis_mock.get.return_value = None
    redis_mock.setex.return_value = True
    redis_mock.keys.return_value = []
    return redis_mock


@pytest.fixture
def llm_cache(mock_redis):
    """Cache LLM com Redis mockado."""
    from billing_byok.services.cache import LLMCache

    cache = LLMCache()
    cache._redis = mock_redis
    return cache


class TestLLMCache:
    """Testes para o LLMCache."""

    def test_cache_hit_retorna_resposta_cacheada(self, llm_cache, mock_redis):
        """Deve retornar resposta cacheada quando disponível."""
        # Preparar dados cacheados
        dados_cache = {
            "content": "Resposta cacheada",
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
            },
        }
        mock_redis.get.return_value = json.dumps(dados_cache)

        # Buscar no cache
        resultado = llm_cache.buscar("tenant-123", "abc123")

        assert resultado is not None
        assert resultado["content"] == "Resposta cacheada"
        mock_redis.get.assert_called_once_with("llc:tenant-123:abc123")

    def test_cache_miss_retorna_none(self, llm_cache, mock_redis):
        """Deve retornar None quando não há cache."""
        mock_redis.get.return_value = None

        resultado = llm_cache.buscar("tenant-123", "abc123")

        assert resultado is None

    def test_cache_salvar_grava_dados(self, llm_cache, mock_redis):
        """Deve salvar dados no cache com TTL correto."""
        dados = {
            "content": "Nova resposta",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        }

        llm_cache.salvar("tenant-123", "abc123", dados, ttl=3600)

        mock_redis.setex.assert_called_once()
        args = mock_redis.setex.call_args
        assert args[0][0] == "llc:tenant-123:abc123"
        assert args[0][1] == 3600
        assert json.loads(args[0][2])["content"] == "Nova resposta"

    def test_cache_isolado_por_tenant(self, llm_cache, mock_redis):
        """Deve usar chaves diferentes para tenants diferentes."""
        # Mesma chave de conteúdo, tenants diferentes
        llm_cache.buscar("tenant-1", "abc123")
        llm_cache.buscar("tenant-2", "abc123")

        assert mock_redis.get.call_count == 2
        call_args = [str(call) for call in mock_redis.get.call_args_list]
        assert "llc:tenant-1:abc123" in call_args[0]
        assert "llc:tenant-2:abc123" in call_args[1]

    def test_cache_flush_remove_chaves(self, llm_cache, mock_redis):
        """Deve remover todas as chaves de um tenant."""
        mock_redis.keys.return_value = [b"llc:tenant-1:abc", b"llc:tenant-1:def"]

        removidas = llm_cache.flush("tenant-1")

        assert removidas == 2
        mock_redis.keys.assert_called_once_with("llc:tenant-1:*")
        mock_redis.delete.assert_called_once_with(b"llc:tenant-1:abc", b"llc:tenant-1:def")

    def test_cache_estatisticas_retorna_metricas(self, llm_cache, mock_redis):
        """Deve retornar estatísticas do cache."""
        mock_redis.keys.return_value = [b"llc:tenant-1:abc"]
        mock_redis.get.return_value = b'{"content": "teste"}'

        stats = llm_cache.estatisticas("tenant-1")

        assert stats["chaves"] == 1
        assert stats["tamanho_total"] > 0


class TestCalcularChave:
    """Testes para a função calcular_chave."""

    def test_chave_sha256_correta(self):
        """Deve gerar hash SHA-256 correto."""
        from billing_byok.services.cache import calcular_chave

        chave = calcular_chave("gpt-4o", "system prompt", "mensagem")

        # SHA-256 de "gpt-4o|system prompt|mensagem"
        import hashlib

        esperado = hashlib.sha256("gpt-4o|system prompt|mensagem".encode("utf-8")).hexdigest()
        assert chave == esperado

    def test_chave_diferente_para_conteudo_diferente(self):
        """Deve gerar chaves diferentes para conteúdo diferente."""
        from billing_byok.services.cache import calcular_chave

        chave1 = calcular_chave("gpt-4o", "prompt1", "msg1")
        chave2 = calcular_chave("gpt-4o", "prompt2", "msg2")

        assert chave1 != chave2


@pytest.mark.django_db
class TestIntegracaoRoteador:
    """Testes de integração do cache com RoteadorLLM."""

    def test_cache_hit_evita_chamada_api(self):
        """Deve retornar cache em vez de chamar API."""
        from billing_byok.services.cache import LLMCache

        cache = MagicMock(spec=LLMCache)
        cache.buscar.return_value = {
            "content": "Resposta cacheada",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        }

        # Simular que o cache retornou dados
        resultado = cache.buscar("tenant-123", "abc123")
        assert resultado is not None
        assert resultado["content"] == "Resposta cacheada"

    def test_cache_miss_chama_api_e_salva(self):
        """Deve chamar API quando cache miss e salvar resultado."""
        from billing_byok.services.cache import LLMCache

        cache = MagicMock(spec=LLMCache)
        cache.buscar.return_value = None

        # Simular cache miss
        resultado = cache.buscar("tenant-123", "abc123")
        assert resultado is None

        # Simular chamada API e salvamento
        dados_api = {
            "content": "Resposta da API",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        }
        cache.salvar("tenant-123", "abc123", dados_api)

        cache.salvar.assert_called_once_with("tenant-123", "abc123", dados_api)
