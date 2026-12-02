# TRACE: 008-alta-coesao-baixo-acoplamento | Fachada MemoriaService — ponto único de acesso à memória agêntica. | sha256:f5e4bd4a
# TRACE: 008-alta-coesao-baixo-acoplamento | Fachada de memória agêntica. | sha256:pendente
"""Fachada MemoriaService — ponto único de acesso à memória agêntica.

Orquestra as 4 camadas (Working, Episodic, Semantic, Procedural) e o
EpochAdapter, respeitando escopo de tenant, configuração efetiva e gate
fail-closed de política de IA.
"""

from __future__ import annotations

import logging
from typing import Any

from .configuracao_efetiva import ConfiguracaoEfetiva, resolver_configuracao_efetiva
from .epoch_adapter import EpochAdapter
from .escopo import EscopoMemoria, resolver_escopo
from .metricas import registrar_injecao, registrar_quarentena
from .sanitizacao import analisar_conteudo_memoria
from .working_memory import WorkingMemory

logger = logging.getLogger(__name__)


def namespace_do_escopo(escopo: EscopoMemoria) -> str:
    """Namespace do EpochDB para o escopo resolvido.

    O slot central carrega o identificador do escopo: ``agente_id`` nos
    escopos de agente/usuário e ``department_id`` no escopo de departamento.
    Sem o ``department_id``, todos os departamentos de um mesmo tenant
    compartilham ``department::`` e a memória vaza entre departamentos.
    """
    escopo_id = escopo.agente_id or escopo.department_id or ""
    return f"{escopo.nivel}:{escopo_id}:{escopo.usuario_id or ''}"


class MemoriaService:
    """Fachada para operações de memória agêntica."""

    def __init__(self, contexto: dict):
        self.contexto = contexto
        self.escopo = resolver_escopo(contexto)
        self.adapter = EpochAdapter(
            tenant_id=self.escopo.tenant_id,
            namespace=namespace_do_escopo(self.escopo),
        )
        self.working = WorkingMemory(sessao_id=contexto.get("sessao_id", ""))
        self._configuracao_efetiva: ConfiguracaoEfetiva | None = None
        self._politica_ia_ativa: bool | None = None
        self.ultimo_trace_injecao: dict[str, Any] = {}

    # ── Gate fail-closed de política de IA ──────────────────────────

    def _verificar_politica_ia(self) -> bool:
        """Verifica se o tenant possui política de IA ativa.

        Sem política ativa ⇒ memória desabilitada (fail-closed).
        Integrado a agente_runtime/grafo/politica_guardrails.py.

        O resultado é cacheado por instância: um turno de chat chama este
        gate em ``injetar_contexto`` e em cada ``armazenar_*``, e a política
        não muda no meio da requisição.
        """
        if self._politica_ia_ativa is not None:
            return self._politica_ia_ativa
        try:
            from interface_no_code.models import PoliticaIA

            ativa = PoliticaIA.objects.filter(tenant_id=self.escopo.tenant_id, ativo=True).exists()
        except Exception:
            logger.exception("Falha ao verificar política de IA — fail-closed")
            ativa = False
        self._politica_ia_ativa = ativa
        return ativa

    def obter_configuracao_efetiva(self) -> ConfiguracaoEfetiva:
        """Retorna a configuração efetiva de memória (com cache por instância)."""
        if self._configuracao_efetiva is None:
            self._configuracao_efetiva = resolver_configuracao_efetiva(self.contexto)
        return self._configuracao_efetiva

    def _registrar_trace_injecao(self, **dados: Any) -> dict[str, Any]:
        """Registra metadados auditáveis da última injeção de memória."""
        base = {
            "tenant_id": self.escopo.tenant_id,
            "escopo": self.escopo.nivel,
            "sessao_id": self.contexto.get("sessao_id", ""),
            "agente_id": self.escopo.agente_id or "",
            "usuario_id": self.escopo.usuario_id or "",
        }
        base.update(dados)
        self.ultimo_trace_injecao = base
        return base

    # ── Injeção de contexto (Fluxo 1) ───────────────────────────────

    def injetar_contexto(self) -> str:
        """Retorna string de memória para injetar no system prompt.

        Retorna vazio se não houver política de IA ativa (fail-closed) ou se
        a configuração efetiva desabilitar memória relevante.
        """
        if not self._verificar_politica_ia():
            self._registrar_trace_injecao(
                bloqueada_por_politica=True,
                motivo="politica_ia_inativa",
                camadas_consultadas=[],
                qtd_recuperada=0,
                qtd_injetada=0,
            )
            registrar_injecao(bloqueada=True, qtd_recuperada=0, qtd_injetada=0)
            logger.info(
                "Memória bloqueada: sem política de IA ativa para tenant %s",
                self.escopo.tenant_id,
            )
            return ""

        cfg = self.obter_configuracao_efetiva()
        query = str(self.contexto.get("query", "") or "")[:500]
        memorias: list[Any] = []
        camadas_consultadas: list[str] = []

        if self.escopo.nivel in ("tenant", "department", "agente", "usuario"):
            if cfg.episodic_habilitado:
                camadas_consultadas.append("episode")
                memorias.extend(self.adapter.search(query=query, memory_type="episode", limite=3))
            if cfg.semantic_habilitado:
                camadas_consultadas.append("semantic_note")
                memorias.extend(
                    self.adapter.search(query=query, memory_type="semantic_note", limite=5)
                )
            if cfg.procedural_habilitado:
                camadas_consultadas.append("skill")
                memorias.extend(self.adapter.search(query=query, memory_type="skill", limite=2))

        snapshot = ""
        if cfg.working_habilitado:
            snapshot = self.adapter.get_hot_summary_snapshot(user_id=self.escopo.usuario_id) or ""

        partes: list[str] = []
        if snapshot:
            partes.append(snapshot)

        injetadas = 0
        vistos_conteudo: set[str] = set()
        budget_chars = max(200, int(cfg.max_tokens_injecao) * 4)
        chars_usados = sum(len(p) for p in partes)

        legado_injetados = 0
        legado_global_habilitado = True
        try:
            from django.conf import settings as dj_settings

            legado_global_habilitado = bool(
                getattr(dj_settings, "MEMORIA_LEGADO_LEITURA_HABILITADA", True)
            )
        except Exception:
            legado_global_habilitado = True
        legado_habilitado = bool(legado_global_habilitado and cfg.legado_leitura_habilitado)
        if legado_habilitado and (cfg.semantic_habilitado or cfg.working_habilitado):
            try:
                from .legado_episodico import carregar_memorias_legadas

                for item in carregar_memorias_legadas(
                    employee_id=str(self.contexto.get("employee_id", "") or ""),
                    limite=3,
                ):
                    chave = " ".join(item.lower().split())
                    if chave in vistos_conteudo or chars_usados + len(item) > budget_chars:
                        continue
                    vistos_conteudo.add(chave)
                    partes.append(item)
                    chars_usados += len(item)
                    legado_injetados += 1
            except Exception:
                logger.debug("Falha ao carregar memória episódica legada", exc_info=True)
        for memoria in memorias:
            if injetadas >= cfg.max_itens_injecao:
                break
            conteudo = str(getattr(memoria, "text", str(memoria)) or "").strip()
            metadata = getattr(memoria, "metadata", {}) or {}
            if metadata.get("quarentena") or metadata.get("suspeita_injecao"):
                continue
            try:
                confianca = float(metadata.get("confianca", 0.5))
            except (TypeError, ValueError):
                # Metadado malformado não pode derrubar a injeção inteira:
                # usa a confiança padrão e segue para os demais itens.
                confianca = 0.5
            if confianca < cfg.min_confianca:
                continue
            chave = " ".join(conteudo.lower().split())
            if not chave or chave in vistos_conteudo:
                continue
            linha = f"- {conteudo[:200]}"
            if chars_usados + len(linha) > budget_chars:
                continue
            vistos_conteudo.add(chave)
            partes.append(linha)
            chars_usados += len(linha)
            injetadas += 1

        resultado = "\n".join(partes) if partes else ""
        trace = self._registrar_trace_injecao(
            bloqueada_por_politica=False,
            camadas_consultadas=camadas_consultadas,
            qtd_recuperada=len(memorias),
            qtd_injetada=injetadas + (1 if snapshot else 0) + legado_injetados,
            legado_itens=legado_injetados,
            min_confianca=cfg.min_confianca,
            escopo_origem_config=cfg.escopo_origem,
        )
        qtd_injetada = int(trace.get("qtd_injetada", 0))
        registrar_injecao(bloqueada=False, qtd_recuperada=len(memorias), qtd_injetada=qtd_injetada)
        logger.info(
            "memoria_injetada",
            extra={
                "tenant_id": self.escopo.tenant_id,
                "sessao_id": self.contexto.get("sessao_id", ""),
                "camadas_consultadas": camadas_consultadas,
                "qtd_recuperada": len(memorias),
                "qtd_injetada": qtd_injetada,
                "legado_itens": legado_injetados,
            },
        )
        return resultado

    # ── Armazenamento (Camadas 2, 3, 4) ─────────────────────────────

    def armazenar_episodio(self, *, episodio: dict) -> None:
        """Armazena episódio na Camada 2 (Episodic), com quarentena anti-injeção."""
        if not self._verificar_politica_ia():
            return
        if not self.obter_configuracao_efetiva().episodic_habilitado:
            return
        conteudo = str(episodio.get("texto", "") or "")
        analise = analisar_conteudo_memoria(conteudo)
        metadados = dict(episodio.get("metadados", {}) or {})
        if analise.suspeito:
            metadados["quarentena"] = True
            metadados["suspeita_injecao"] = True
            registrar_quarentena()
        self.adapter.remember(
            content=analise.conteudo_limpo,
            memory_type="episode",
            metadata=metadados,
            triples=episodio.get("triples"),
        )

    def armazenar_nota(self, *, nota: dict) -> None:
        """Armazena nota semântica na Camada 3 (Semantic), com quarentena anti-injeção."""
        if not self._verificar_politica_ia():
            return
        if not self.obter_configuracao_efetiva().semantic_habilitado:
            return
        conteudo = str(nota.get("conteudo", "") or "")
        analise = analisar_conteudo_memoria(conteudo)
        metadados = dict(nota.get("metadados", {}) or {})
        if analise.suspeito:
            metadados["quarentena"] = True
            metadados["suspeita_injecao"] = True
            metadados["motivos_quarentena"] = list(analise.motivos[:5])
            metadados["confianca"] = min(float(metadados.get("confianca", 0.5)), 0.1)
            registrar_quarentena()
        self.adapter.remember(
            content=analise.conteudo_limpo,
            memory_type="semantic_note",
            metadata=metadados,
            triples=nota.get("triples"),
        )

    def armazenar_procedimento(self, *, proc: dict) -> None:
        """Armazena procedimento na Camada 4 (Procedural - SKILL), com quarentena anti-injeção."""
        if not self._verificar_politica_ia():
            return
        if not self.obter_configuracao_efetiva().procedural_habilitado:
            return
        descricao = str(proc.get("descricao", "") or "")
        analise = analisar_conteudo_memoria(descricao)
        metadados = dict(proc.get("metadados", {}) or {})
        if analise.suspeito:
            metadados["quarentena"] = True
            metadados["suspeita_injecao"] = True
            registrar_quarentena()
        self.adapter.remember_skill(
            skill_name=proc.get("nome", ""),
            description=analise.conteudo_limpo,
            steps=proc.get("passos", []),
            tool_schema=proc.get("schema_tool"),
            metadata=metadados,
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
        """Recupera memórias relevantes respeitando configuração efetiva."""
        if not self._verificar_politica_ia():
            return []

        cfg = self.obter_configuracao_efetiva()
        mapa_camadas = [
            ("episode", cfg.episodic_habilitado),
            ("semantic_note", cfg.semantic_habilitado),
            ("skill", cfg.procedural_habilitado),
        ]
        camadas_ativas = [tipo for tipo, ativa in mapa_camadas if ativa]
        if not camadas_ativas:
            return []

        limite_camada = max(1, limite // len(camadas_ativas))
        memorias: list[Any] = []
        for memory_type in camadas_ativas:
            memorias.extend(
                self.adapter.search(query=query, memory_type=memory_type, limite=limite_camada)
            )

        vistos: set[str] = set()
        unicas: list[Any] = []
        for memoria in memorias:
            mid = str(getattr(memoria, "id", None) or getattr(memoria, "atom_id", "") or "")
            if mid and mid in vistos:
                continue
            if mid:
                vistos.add(mid)
            metadata = getattr(memoria, "metadata", {}) or {}
            if metadata.get("quarentena") or metadata.get("suspeita_injecao"):
                continue
            try:
                confianca = float(metadata.get("confianca", 0.5))
            except (TypeError, ValueError):
                confianca = 0.5
            if confianca < cfg.min_confianca:
                continue
            unicas.append(memoria)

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
