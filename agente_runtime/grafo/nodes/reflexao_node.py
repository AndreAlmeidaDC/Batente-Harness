# TRACE: 008-alta-coesao-baixo-acoplamento | ReflexaoNode: Avalia a resposta final do agente e pede auto-correção quando necessário. | sha256:74697e64
# TRACE: 008-alta-coesao-baixo-acoplamento | `ReflexaoNode` — auto-avaliação e correção de resposta final | sha256:placeholder
"""ReflexaoNode: Avalia a resposta final do agente e pede auto-correção quando necessário.

Implementa o padrão ReAct + reflexão: antes de encerrar a sessão, o nó
reexamina a última resposta do assistente contra os requisitos do template
e, se houver violações e ainda restarem ciclos de reflexão, devolve o
controle ao AgenteNode com uma mensagem de auto-correção em vez de finalizar.

Isso permite ao agente lidar com tarefas complexas e longas: ele revisa o
próprio trabalho, identifica lacunas e refina a resposta antes de entregar.
"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
    _ultima_ai_final,
)


class ReflexaoNode(BaseNode):
    """Node de auto-avaliação e correção (ReAct + reflexão).

    Fluxo:
    1. Pega a última AIMessage final (sem tool_calls pendentes).
    2. Valida contra ``regras_requisitos`` do template.
    3. Se houver violações e ciclos restantes → insere mensagem de
       auto-correção e retorna o agente para novo processamento.
    4. Se aprovado ou ciclos esgotados → retorna vazio (grafo encerra).
    """

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        session_id = estado["session_id"][:8]
        turno = estado["current_turn"]

        ultima_ai = _ultima_ai_final({"messages": list(estado.get("messages", []))})
        if ultima_ai is None:
            # Não há resposta final para avaliar — deixa seguir.
            return {}

        conteudo = str(getattr(ultima_ai, "content", ""))
        if not conteudo.strip():
            return {}

        # Lê configuração de reflexão do estado (injetada pelo _estado_inicial).
        modo_reflexivo = bool(estado.get("modo_reflexivo", False))
        max_ciclos = int(estado.get("max_ciclos_reflexao", 0))
        ciclo_atual = int(estado.get("ciclo_reflexao_atual", 0))

        if not modo_reflexivo or max_ciclos <= 0 or ciclo_atual >= max_ciclos:
            # Reflexão desligada ou esgotada: encerra normalmente.
            return {}

        # Valida contra requisitos do template.
        regras = estado.get("regras_requisitos") or []
        if not regras:
            return {}

        from agente_runtime.requisitos import validar_requisitos as _validar

        veredito = _validar([{"role": "assistant", "content": conteudo}], list(regras))
        violacoes = veredito.get("violacoes") or []

        if not violacoes:
            # Resposta atende aos requisitos — aprova e encerra.
            _adicionar_step(
                estado.setdefault("live_status", {"phase": "idle", "steps": []}),
                "reflexao",
                f"Resposta aprovada após {ciclo_atual} ciclo(s) de reflexão.",
                phase="reflexao",
                ciclo=ciclo_atual,
                result="aprovado",
            )
            _salvar_live_status(estado["session_id"], estado["live_status"])
            return {"status": "COMPLETED"}

        # Há violações: pede auto-correção se ainda houver ciclos.
        proximo_ciclo = ciclo_atual + 1
        if proximo_ciclo > max_ciclos:
            # Ciclos esgotados: encerra mesmo com violações (registra trace).
            _adicionar_step(
                estado.setdefault("live_status", {"phase": "idle", "steps": []}),
                "reflexao",
                f"Ciclos de reflexão esgotados ({max_ciclos}); resposta entregue com {len(violacoes)} pendência(ens).",
                phase="reflexao",
                ciclo=proximo_ciclo,
                result="ciclos_esgotados",
                violacoes=len(violacoes),
            )
            _salvar_live_status(estado["session_id"], estado["live_status"])
            return {"status": "COMPLETED"}

        # Monta mensagem de auto-correção e retorna ao agente.
        lista_violacoes = "\n".join(f"- {v}" for v in violacoes[:5])
        correcao = (
            "## Auto-avaliação (reflexão)\n"
            "Sua resposta anterior não atende totalmente aos requisitos. "
            "Revise e refine a resposta antes de entregar:\n\n"
            f"{lista_violacoes}\n\n"
            "Considere os requisitos do agente e tente novamente."
        )

        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "reflexao",
            f"Violações detectadas ({len(violacoes)}); solicitando auto-correção — ciclo {proximo_ciclo}/{max_ciclos}.",
            phase="reflexao",
            ciclo=proximo_ciclo,
            result="solicitando_correcao",
            violacoes=len(violacoes),
        )
        _salvar_live_status(estado["session_id"], live)

        return {
            "messages": [
                HumanMessage(
                    content=correcao,
                    additional_kwargs={"reflexao_ciclo": proximo_ciclo},
                )
            ],
            "ciclo_reflexao_atual": proximo_ciclo,
            "status": "RUNNING",
        }
