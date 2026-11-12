# TRACE: 008-alta-coesao-baixo-acoplamento | Cache LLM via Redis/django-redis | sha256:edaf561e
"""Cache de LLM — módulo de cache transparente para respostas de LLM.

Fornece cache content-hash com Redis, isolado por tenant.
Fallback gracioso quando Redis está indisponível.

Uso:
    cache = LLMCache()
    resultado = cache.buscar(tenant_id, chave)
    if resultado is None:
        resultado = chamar_api(...)
        cache.salvar(tenant_id, chave, resultado)
"""

import hashlib
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Prefixo das chaves no Redis
_PREFIXO = "llc"

# TTL padrão: 1 hora
TTL_PADRAO = 3600


def _obter_redis():
    """Obtém conexão Redis. Retorna None se indisponível."""
    try:
        from django_redis import get_redis_connection

        return get_redis_connection("default")
    except Exception:
        logger.debug("Redis indisponível — cache desabilitado")
        return None


def calcular_chave(modelo: str, system_prompt: str, mensagem: str) -> str:
    """Calcula chave SHA-256 baseada no conteúdo da requisição.

    Args:
        modelo: Nome do modelo LLM (ex: 'gpt-4o-mini')
        system_prompt: Prompt de sistema
        mensagem: Mensagem do usuário

    Returns:
        Hash SHA-256 hexadecimal (64 caracteres)
    """
    conteudo = f"{modelo}|{system_prompt}|{mensagem}"
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


class LLMCache:
    """Cache de respostas LLM com Redis.

    Fornece operações de cache transparentes com isolamento por tenant.
    Se Redis estiver indisponível, opera como no-op.
    """

    def __init__(self):
        """Inicializa o cache. Conexão é lazy."""
        self._redis = None

    def _conexao(self):
        """Obtém conexão Redis (lazy)."""
        if self._redis is None:
            self._redis = _obter_redis()
        return self._redis

    def _chave_completa(self, tenant_id: str, chave: str) -> str:
        """Monta chave completa com prefixo e tenant.

        Args:
            tenant_id: ID do tenant
            chave: Chave do conteúdo (hash SHA-256)

        Returns:
            Chave completa: llc:{tenant_id}:{chave}
        """
        return f"{_PREFIXO}:{tenant_id}:{chave}"

    def buscar(self, tenant_id: str, chave: str) -> dict | None:
        """Busca resposta no cache.

        Args:
            tenant_id: ID do tenant para isolamento
            chave: Chave SHA-256 do conteúdo

        Returns:
            Dados cacheados ou None se miss/indisponível
        """
        redis = self._conexao()
        if redis is None:
            return None

        try:
            chave_completa = self._chave_completa(tenant_id, chave)
            dados = redis.get(chave_completa)
            if dados is not None:
                return json.loads(dados)
            return None
        except Exception:
            logger.debug("Erro ao buscar cache", exc_info=True)
            return None

    def salvar(self, tenant_id: str, chave: str, valor: dict, ttl: int = TTL_PADRAO) -> None:
        """Salva resposta no cache.

        Args:
            tenant_id: ID do tenant para isolamento
            chave: Chave SHA-256 do conteúdo
            valor: Dados a cachear (deve ser serializável em JSON)
            ttl: Tempo de vida em segundos (padrão: 3600)
        """
        redis = self._conexao()
        if redis is None:
            return

        try:
            chave_completa = self._chave_completa(tenant_id, chave)
            dados = json.dumps(valor, ensure_ascii=False, default=str)
            redis.setex(chave_completa, ttl, dados)
        except Exception:
            logger.debug("Erro ao salvar cache", exc_info=True)

    def flush(self, tenant_id: str) -> int:
        """Remove todas as chaves de um tenant.

        Args:
            tenant_id: ID do tenant

        Returns:
            Número de chaves removidas
        """
        redis = self._conexao()
        if redis is None:
            return 0

        try:
            padrao = f"{_PREFIXO}:{tenant_id}:*"
            chaves = redis.keys(padrao)
            if chaves:
                redis.delete(*chaves)
                return len(chaves)
            return 0
        except Exception:
            logger.debug("Erro ao flush cache", exc_info=True)
            return 0

    def estatisticas(self, tenant_id: str) -> dict:
        """Retorna estatísticas do cache do tenant.

        Args:
            tenant_id: ID do tenant

        Returns:
            Dict com métricas: chaves, tamanho_total
        """
        redis = self._conexao()
        if redis is None:
            return {"chaves": 0, "tamanho_total": 0}

        try:
            padrao = f"{_PREFIXO}:{tenant_id}:*"
            chaves = redis.keys(padrao)
            return {
                "chaves": len(chaves),
                "tamanho_total": sum(len(redis.get(k) or b"") for k in chaves),
            }
        except Exception:
            logger.debug("Erro ao obter estatísticas", exc_info=True)
            return {"chaves": 0, "tamanho_total": 0}
