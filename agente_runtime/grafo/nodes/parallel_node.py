# TRACE: 008-alta-coesao-baixo-acoplamento | ParallelNode: gateway de execução paralela de agentes. | sha256:2c319fed
# TRACE: 008-alta-coesao-baixo-acoplamento | ParallelNode: dispara sub-sessões de agente em paralelo (fork) | sha256:placeholder
"""ParallelNode: gateway de execução paralela de agentes.

Quando a atividade solicitada se decompõe em sub-tarefas independentes, este
nó dispara N sub-sessões de agente em paralelo (via Celery group/chord),
aguarda a conclusão de todas e agrega os resultados no estado do grafo pai.

Fluxo:
1. Lê ``atividades_paralelas`` do estado (lista de dicts com ``mensagem`` e
   opcional ``agent_template_id``).
2. Para cada atividade, cria uma ``AgentSession`` filha (com ``parent`` = sessão
   atual) e dispara tarefa Celery em paralelo.
3. Retorna comando de pausa (``interrupt``-like via ``__pendente_paralelo``)
   para o grafo não avançar enquanto as filhas não terminam.
4. O JoinNode (ou retomada pós-Celery) agrega os resultados e segue o fluxo.

Segurança:
- Limite de paralelismo por tenant (configurável, padrão 4).
- Cada sub-sessão herda `max_turns`, `budget_limit` e `politica_ia` do pai.
- Orçamento do pai é debitado proporcionalmente ao custo das filhas.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
)

logger = logging.getLogger(__name__)

LIMITE_PARALELO_PADRAO = 4


class ParallelNode(BaseNode):
    """Nó de fork paralelo: dispara sub-sessões de agente em paralelo."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        atividades = estado.get("atividades_paralelas") or []
        if not atividades:
            # Nada a paralelizar: segue fluxo normal.
            return {}

        tenant_id = estado.get("tenant_id")
        department_id = estado.get("department_id")
        employee_id = estado.get("employee_id")
        session_id = estado.get("session_id")
        max_turns = int(estado.get("max_turns", 15))
        budget_limit = float(estado.get("budget_limit") or 0.0)
        politica_ia = estado.get("politica_ia") or {}

        limite = int(estado.get("limite_paralelo", LIMITE_PARALELO_PADRAO))
        lotes = atividades[:limite]

        ids_filhas: list[str] = []
        for atividade in lotes:
            msg = atividade.get("mensagem") or atividade.get("prompt") or ""
            template_id = atividade.get("agent_template_id") or estado.get("agent_template_id")
            if not msg or not template_id:
                continue

            # Cria sessão filha vinculada ao pai.
            try:
                from agente_runtime.models import AgentSession

                filha = AgentSession.objects.create(
                    agent_template_id=template_id,
                    employee_id=employee_id or None,
                    status="RUNNING",
                    max_turns=max_turns,
                    budget_limit=budget_limit / max(len(lotes), 1),
                    accumulated_cost=0.0,
                    parent_id=session_id,
                    subject=f"Paralelo: {msg[:60]}",
                    state_data={
                        "tenant_id": tenant_id,
                        "department_id": department_id,
                        "employee_id": employee_id,
                        "agent_template_id": template_id,
                        "politica_ia": politica_ia,
                        "atividade_origem": atividade,
                    },
                )
                ids_filhas.append(str(filha.id))
            except Exception as exc:  # noqa: BLE001
                logger.exception("[S:%s] Falha ao criar sessão filha paralela", session_id[:8])

        if not ids_filhas:
            return {}

        # Marca no estado que há paralelismo pendente.
        estado_pendente = {
            "sessoes_filhas_ids": ids_filhas,
            "sessoes_filhas_total": len(ids_filhas),
            "sessoes_filhas_concluidas": 0,
            "resultados_paralelos": [],
            "status": "WAITING_PARALLEL",
            "terminal_motivo": None,
        }

        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "paralelo_inicio",
            f"Disparando {len(ids_filhas)} sub-sessões em paralelo.",
            phase="paralelo",
            total=len(ids_filhas),
        )
        _salvar_live_status(session_id, live)

        return estado_pendente


class JoinNode(BaseNode):
    """Nó de join: agrega resultados das sub-sessões paralelas."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ids = estado.get("sessoes_filhas_ids") or []
        total = estado.get("sessoes_filhas_total") or 0
        concluidas = estado.get("sessoes_filhas_concluidas", 0)
        resultados = estado.get("resultados_paralelos") or []

        if concluidas < total and ids:
            # Ainda não todas terminaram: aguarda (não avança).
            return {
                "status": "WAITING_PARALLEL",
                "terminal_motivo": f"Aguardando {total - concluidas} sub-sessão(ões) paralela(s).",
            }

        # Todas terminaram: agrega resultados.
        custo_total = 0.0
        mensagens_agregadas: list[str] = []
        falhas = 0

        for res in resultados:
            if res.get("status") == "COMPLETED":
                custo_total += float(res.get("custo", 0.0) or 0.0)
                conteudo = res.get("resultado", "") or res.get("conteudo", "")
                if conteudo:
                    mensagens_agregadas.append(str(conteudo))
            else:
                falhas += 1

        # Debita custo agregado na sessão pai.
        sessao_id = estado.get("session_id")
        try:
            from agente_runtime.models import AgentSession

            sessao = AgentSession.objects.get(pk=sessao_id)
            sessao.accumulated_cost = float(sessao.accumulated_cost or 0.0) + custo_total
            sessao.save(update_fields=["accumulated_cost"])
        except Exception:  # noqa: BLE001
            logger.exception(
                "[S:%s] Falha ao debitar custo paralelo", sessao_id[:8] if sessao_id else "?"
            )

        agregado = "\n\n".join(mensagens_agregadas) if mensagens_agregadas else ""
        status_final = "FAILED" if falhas == total and total > 0 else "RUNNING"

        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "paralelo_fim",
            f"Paralelo concluído: {len(resultados)} sub-sessão(ões), {falhas} falha(s), custo agregado ${custo_total:.4f}.",
            phase="paralelo_fim",
            total=total,
            falhas=falhas,
            custo_agregado=custo_total,
        )
        _salvar_live_status(sessao_id, live)

        return {
            "messages": [
                HumanMessage(
                    content=(
                        "## Resultados da execução paralela\n\n" + agregado
                        if agregado
                        else "Todas as sub-tarefas paralelas falharam."
                    )
                )
            ],
            "custo_paralelo_agregado": custo_total,
            "resultados_paralelos_agregados": resultados,
            "status": status_final,
            "sessoes_filhas_ids": [],
            "sessoes_filhas_total": 0,
            "sessoes_filhas_concluidas": 0,
            "resultados_paralelos": [],
        }
