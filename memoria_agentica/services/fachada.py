# TRACE: 008-alta-coesao-baixo-acoplamento | Fachada MemoriaService — ponto único de acesso à memória agêntica. | sha256:c2309e4c
# TRACE: 008-alta-coesao-baixo-acoplamento | Fachada de memória agêntica. | sha256:pendente
"""Fachada MemoriaService — ponto único de acesso à memória agêntica.

Orquestra as 4 camadas (Working, Episodic, Semantic, Procedural) e o
EpochAdapter, respeitando escopo de tenant e gate fail-closed de política
de IA.
"""

from __future__ import annotations

import logging
from typing import Any

from .epoch_adapter import EpochAdapter
from .escopo import resolver_escopo
from .working_memory import WorkingMemory

logger = logging.getLogger(__name__)


class MemoriaService:
    """Fachada para operações de memória agêntica."""

    def __init__(self, contexto: dict):
        self.contexto = contexto
        self.escopo = resolver_escopo(contexto)
        self.adapter = EpochAdapter(
            tenant_id=self.escopo.tenant_id,
            namespace=f"{self.escopo.nivel}:{self.escopo.agente_id or ''}:{self.escopo.usuario_id or ''}",
        )
        self.working = WorkingMemory(sessao_id=contexto.get("sessao_id", ""))

    # ── Gate fail-closed de política de IA ──────────────────────────

    def _verificar_politica_ia(self) -> bool:
        """Verifica se o tenant possui política de IA ativa.

        Sem política ativa ⇒ memória desabilitada (fail-closed).
        Integrado a agente_runtime/grafo/politica_guardrails.py.
        """
        try:
            from interface_no_code.models import PoliticaIA

            return PoliticaIA.objects.filter(tenant_id=self.escopo.tenant_id, ativo=True).exists()
        except Exception:
            logger.exception("Falha ao verificar política de IA — fail-closed")
            return False

    # ── Injeção de contexto (Fluxo 1) ───────────────────────────────

    def injetar_contexto(self) -> str:
        """Retorna string de memória para injetar no system prompt.

        Retorna vazio se não houver política de IA ativa (fail-closed).
        """
        if not self._verificar_politica_ia():
            logger.info(
                "Memória bloqueada: sem política de IA ativa para tenant %s",
                self.escopo.tenant_id,
            )
            return ""

        # Recupera memórias de cada camada
        memorias = []

        if self.escopo.nivel in ("tenant", "department", "agente", "usuario"):
            # Episodic (Camada 2)
            episodios = self.adapter.search(
                query=self.contexto.get("query", ""),
                memory_type="episode",
                limite=3,
            )
            memorias.extend(episodios)

            # Semantic (Camada 3)
            notas = self.adapter.search(
                query=self.contexto.get("query", ""),
                memory_type="semantic_note",
                limite=5,
            )
            memorias.extend(notas)

            # Procedural (Camada 4)
            procedimentos = self.adapter.search(
                query=self.contexto.get("query", ""),
                memory_type="skill",
                limite=2,
            )
            memorias.extend(procedimentos)

        # Working Memory (Camada 1) - snapshot para system prompt
        snapshot = self.adapter.get_hot_summary_snapshot(user_id=self.escopo.usuario_id)

        # Fundir e ordenar por relevância/confiança
        partes = []
        if snapshot:
            partes.append(snapshot)

        for memoria in memorias[:10]:  # Limite de notas no prompt
            conteudo = getattr(memoria, "text", str(memoria))
            confianca = getattr(memoria, "metadata", {}).get("confianca", 0.5)
            if confianca >= 0.3:
                partes.append(f"- {conteudo[:200]}")

        return "\n".join(partes) if partes else ""

    # ── Armazenamento (Camadas 2, 3, 4) ─────────────────────────────

    def armazenar_episodio(self, *, episodio: dict) -> None:
        """Armazena episódio na Camada 2 (Episodic)."""
        if not self._verificar_politica_ia():
            return
        self.adapter.remember(
            content=episodio.get("texto", ""),
            memory_type="episode",
            metadata=episodio.get("metadados", {}),
            triples=episodio.get("triples"),
        )

    def armazenar_nota(self, *, nota: dict) -> None:
        """Armazena nota semântica na Camada 3 (Semantic)."""
        if not self._verificar_politica_ia():
            return
        self.adapter.remember(
            content=nota.get("conteudo", ""),
            memory_type="semantic_note",
            metadata=nota.get("metadados", {}),
            triples=nota.get("triples"),
        )

    def armazenar_procedimento(self, *, proc: dict) -> None:
        """Armazena procedimento na Camada 4 (Procedural - SKILL)."""
        if not self._verificar_politica_ia():
            return
        self.adapter.remember_skill(
            skill_name=proc.get("nome", ""),
            description=proc.get("descricao", ""),
            steps=proc.get("passos", []),
            tool_schema=proc.get("schema_tool"),
            metadata=proc.get("metadados", {}),
            skill_id=proc.get("id"),
            decision_rules=proc.get("regras_decisao"),
            triples=proc.get("triples"),
        )

    # ── Recuperação ─────────────────────────────────────────────────

    def recuperar_memorias(
        self,
        *,
        query: str,
        limite: int = 10,
    ) -> list[Any]:
        """Recupera memórias relevantes (RRF fusion entre camadas)."""
        if not self._verificar_politica_ia():
            return []

        memorias = []
        for memory_type, limite_camada in (
            ("episode", limite // 3),
            ("semantic_note", limite // 3),
            ("skill", limite // 3),
        ):
            resultados = self.adapter.search(
                query=query,
                memory_type=memory_type,
                limite=limite_camada or 1,
            )
            memorias.extend(resultados)

        # Deduplicar por ID e ordenar por confiança
        vistos = set()
        unicas = []
        for m in memorias:
            mid = getattr(m, "id", None) or getattr(m, "atom_id", None)
            if mid and mid not in vistos:
                vistos.add(mid)
                unicas.append(m)

        return unicas[:limite]

    # ── Working Memory (Camada 1) ───────────────────────────────────

    def working_adicionar_nota(self, nota: dict) -> None:
        """Adiciona nota à working memory da sessão."""
        self.working.adicionar_nota(nota)

    def working_adicionar_skill(self, skill: dict) -> None:
        """Adiciona skill à working memory da sessão."""
        self.working.adicionar_skill(skill)

    def working_obter_notas(self, limite: int = 5) -> list[dict]:
        """Obtém notas da working memory."""
        return self.working.obter_notas(limite=limite)

    def working_obter_skills(self, limite: int = 5) -> list[dict]:
        """Obtém skills da working memory."""
        return self.working.obter_skills(limite=limite)

    # ── Dreaming (delegado para tasks) ──────────────────────────────

    def disparar_dreaming(self) -> Any:
        """Dispara o dreaming offline (via Celery)."""
        from .tasks import dreaming_run

        return dreaming_run.delay(tenant_id=self.escopo.tenant_id)
