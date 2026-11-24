# TRACE: 008-alta-coesao-baixo-acoplamento | Working Memory (Camada 1) — memória volátil de turno. | sha256:dbc5eaf4
# TRACE: 008-alta-coesao-baixo-acoplamento | Working Memory (Camada 1) - state_data + cache Django. | sha256:pendente
"""Working Memory (Camada 1) — memória volátil de turno.

Reside no ``state_data`` da ``AgentSession`` durante a execução e é
espelhada no cache Django sob a chave ``memoria_working:{sessao_id}``
(TTL 24h), garantindo consistência entre workers Celery.
"""

from __future__ import annotations

import logging
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)

# TTL do espelho de working memory no cache: 24 horas.
WORKING_MEMORY_TTL_S = 24 * 60 * 60


class WorkingMemory:
    """Gerencia a working memory de uma sessão."""

    def __init__(self, sessao_id: str):
        self.sessao_id = sessao_id
        self.chave_cache = f"memoria_working:{sessao_id}"

    def obter(self) -> dict[str, Any] | None:
        """Retorna a working memory do cache Django."""
        return cache.get(self.chave_cache)

    def salvar(self, dados: dict[str, Any], ttl: int = WORKING_MEMORY_TTL_S) -> None:
        """Salva a working memory no cache Django."""
        cache.set(self.chave_cache, dados, timeout=ttl)

    def limpar(self) -> None:
        """Remove a working memory do cache Django."""
        cache.delete(self.chave_cache)

    def adicionar_nota(self, nota: dict[str, Any]) -> None:
        """Adiciona uma nota à working memory da sessão."""
        dados = self.obter() or {"notas": [], "skills": [], "fatos": []}
        dados.setdefault("notas", []).append(nota)
        self.salvar(dados)

    def obter_notas(self, limite: int = 5) -> list[dict[str, Any]]:
        """Retorna as últimas N notas da working memory."""
        dados = self.obter() or {}
        notas = dados.get("notas", [])
        return notas[-limite:] if notas else []

    def adicionar_skill(self, skill: dict[str, Any]) -> None:
        """Adiciona um skill procedimental à working memory."""
        dados = self.obter() or {"notas": [], "skills": [], "fatos": []}
        dados.setdefault("skills", []).append(skill)
        self.salvar(dados)

    def obter_skills(self, limite: int = 5) -> list[dict[str, Any]]:
        """Retorna os últimos N skills da working memory."""
        dados = self.obter() or {}
        skills = dados.get("skills", [])
        return skills[-limite:] if skills else []
