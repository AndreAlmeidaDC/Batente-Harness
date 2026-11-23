# TRACE: 008-alta-coesao-baixo-acoplamento | Runtime legado | sha256:3ea59baf
"""Runtime do agente: orquestra a sessão com o grafo LangGraph.

Cada execução usa o checkpointer durável (Postgres/SQLite) por `thread_id`
(= session_id), chama o roteador de LLM (BYOK ou plataforma) registrando
evento + custo, congela em aprovação humana via `interrupt()` e retoma por
`Command(resume=...)`.
"""

import logging
import time

from agente_runtime.auditoria.registro import registrar_evento, registrar_uso_llm
from agente_runtime.grafo.checkpointer import configuracao_thread, obter_checkpointer
from agente_runtime.grafo.loop import construir_grafo, solicitar_aprovacao
from agente_runtime.grafo.modelo import hiperparametros_do_template
from billing_byok.services.roteador import PROVEDORES_BYOK, RoteadorLLM, RoteamentoError
from langgraph.types import Command

logger = logging.getLogger(__name__)

MARCAR_APROVACAO = "SOLICITAR_APROVACAO"
MARCAR_FINAL = "RESPOSTA_FINAL"


class RuntimeDoAgente:
    """Executa e retoma sessões de agente de ponta a ponta."""

    def __init__(self, roteador=None):
        self.roteador = roteador or RoteadorLLM()

    # -- nós do grafo -------------------------------------------------------

    def _perceber(self, estado):
        """Monta o contexto inicial a partir das mensagens acumuladas."""
        return {"messages": estado.get("messages", [])}

    def _planejar(self, estado):
        """Decide o próximo passo chamando o LLM e registrando custo."""
        tenant_id = estado.get("tenant_id")
        if not tenant_id:
            return {"status": "FAILED"}
        inicio = time.monotonic()
        try:
            hyperparameters = hiperparametros_do_template(
                estado.get("agent_template_id"), tenant_id
            )
            resposta = self.roteador.chamar(
                tenant_id,
                estado["messages"],
                max_tokens=(hyperparameters or {}).get("max_tokens", 1024),
                hyperparameters=hyperparameters,
            )
        except RoteamentoError as exc:
            logger.warning("Falha de roteamento no turno %s: %s", estado["current_turn"], exc)
            self._registrar_evento(
                session_id=estado["session_id"],
                turn=estado["current_turn"],
                tipo="no",
                no="planejar",
                detalhe={"erro": str(exc)},
            )
            return {"status": "FAILED"}

        duracao_ms = int((time.monotonic() - inicio) * 1000)
        custo = self._custo(resposta)
        provider, config = self.roteador.resolver_provedor(tenant_id)
        modelo = (
            (RoteadorLLM._extract_model_name(config) or self.roteador.plan_model(provider, config))
            if config
            else provider
        )
        self._registrar_uso_llm(
            estado,
            provider=provider or "desconhecido",
            modelo=modelo,
            uso=resposta["usage"],
            custo=custo,
            duracao_ms=duracao_ms,
        )
        return {
            "messages": [
                *estado["messages"],
                {"role": "assistant", "content": resposta["content"]},
            ],
            "accumulated_cost": estado["accumulated_cost"] + custo,
        }

    def _agir(self, estado):
        """Executa a ação decidida pelo modelo (aprovação ou resposta final)."""
        if self._requer_aprovacao(estado):
            pedido = self._criar_pedido_aprovacao(estado)
            decisao = solicitar_aprovacao(estado, descricao=self._descricao_acao(estado))
            self._registrar_decisao_aprovacao(pedido, decisao)
            if not decisao.get("aprovado"):
                return {
                    "status": "COMPLETED",
                    "aprovacao": {"aprovado": False, "motivo": decisao.get("motivo", "")},
                }
        return {"status": "COMPLETED" if self._acao_eh_final(estado) else "RUNNING"}

    def _observar(self, estado):
        """Persiste o estado e avança o turno."""
        return {"current_turn": estado["current_turn"] + 1}

    # -- orquestração -------------------------------------------------------

    def rodar(self, sessao, mensagem_inicial):
        """Inicia ou continua uma sessão com uma nova mensagem do usuário."""
        estado = self._estado_inicial(sessao, mensagem_inicial)
        grafo = construir_grafo(self._nos(), checkpointer=obter_checkpointer())
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(estado, config=config)
        return self._persistir(sessao, resultado)

    def retomar(self, sessao, decisao):
        """Retoma uma sessão congelada em aprovação com a decisão humana."""
        grafo = construir_grafo(self._nos(), checkpointer=obter_checkpointer())
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(Command(resume=decisao), config=config)
        return self._persistir(sessao, resultado)

    def _nos(self):
        return {
            "perceber": self._perceber,
            "planejar": self._planejar,
            "agir": self._agir,
            "observar": self._observar,
        }

    def _estado_inicial(self, sessao, mensagem_inicial):
        estado = dict(sessao.state_data or {})
        estado.update(
            {
                "session_id": str(sessao.id),
                "tenant_id": str(sessao.employee.department.tenant_id),
                "department_id": str(sessao.employee.department_id),
                "employee_id": str(sessao.employee_id),
                "messages": [
                    *estado.get("messages", []),
                    {"role": "user", "content": mensagem_inicial},
                ],
                "current_turn": sessao.current_turn,
                "max_turns": sessao.max_turns,
                "accumulated_cost": float(sessao.accumulated_cost),
                "status": "RUNNING",
                "pending_approval": False,
                "aprovacao": None,
            }
        )
        return estado

    def _persistir(self, sessao, resultado):
        """Salva o estado final na sessão e define o status no banco."""
        if "__interrupt__" in resultado:
            sessao.status = "WAITING_FOR_APPROVAL"
            sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
            sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
            sessao.state_data = {k: v for k, v in resultado.items() if k != "__interrupt__"}
            sessao.save(update_fields=["status", "current_turn", "accumulated_cost", "state_data"])
            logger.info(
                "Sessão %s congelada para aprovação no turno %s", sessao.id, sessao.current_turn
            )
            return sessao.state_data

        sessao.status = resultado.get("status", "COMPLETED")
        sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
        sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
        sessao.state_data = dict(resultado)
        sessao.finished_at = (
            None if sessao.status == "RUNNING" else sessao.finished_at or timezone_now()
        )
        sessao.save(
            update_fields=[
                "status",
                "current_turn",
                "accumulated_cost",
                "state_data",
                "finished_at",
            ]
        )
        logger.info(
            "Sessão %s finalizada com status %s no turno %s (custo %.6f)",
            sessao.id,
            sessao.status,
            sessao.current_turn,
            sessao.accumulated_cost,
        )
        return sessao.state_data

    # -- auxiliares ---------------------------------------------------------

    @staticmethod
    def _custo(resposta):
        """Estima o custo da chamada a partir do uso de tokens."""
        tokens = resposta.get("usage", {})
        return (tokens.get("prompt_tokens", 0) / 1_000_000) * 3 + (
            tokens.get("completion_tokens", 0) / 1_000_000
        ) * 15

    def _registrar_uso_llm(self, estado, *, provider, modelo, uso, custo, duracao_ms):
        from agente_runtime.models import AgentSession

        try:
            sessao = AgentSession.objects.get(pk=estado["session_id"])
        except AgentSession.DoesNotExist:
            return
        registrar_uso_llm(
            session=sessao,
            turn=estado["current_turn"],
            no="planejar",
            tenant_id=estado["tenant_id"],
            department_id=estado.get("department_id"),
            provider=provider,
            modelo=modelo,
            prompt_tokens=uso.get("prompt_tokens", 0),
            completion_tokens=uso.get("completion_tokens", 0),
            custo=custo,
        )

    @staticmethod
    def _acao_eh_final(estado):
        ultima = estado["messages"][-1]["content"] if estado["messages"] else ""
        return MARCAR_FINAL in ultima or estado["current_turn"] >= 14

    @staticmethod
    def _requer_aprovacao(estado):
        ultima = estado["messages"][-1]["content"] if estado["messages"] else ""
        return MARCAR_APROVACAO in ultima

    @staticmethod
    def _descricao_acao(estado):
        ultima = estado["messages"][-1]["content"] if estado["messages"] else ""
        return ultima[:500]

    def _criar_pedido_aprovacao(self, estado):
        from interface_no_code.models import ApprovalRequest

        pedido, _ = ApprovalRequest.objects.get_or_create(
            session_id=estado["session_id"],
            status="PENDING",
            defaults={
                "employee_id": estado["employee_id"],
                "action_description": "Ação mutável solicitada pelo agente",
                "proposed_payload": {"mensagem": self._descricao_acao(estado)},
            },
        )
        return pedido

    def _registrar_decisao_aprovacao(self, pedido, decisao):
        aprovado = bool(decisao.get("aprovado"))
        pedido.status = "APPROVED" if aprovado else "REJECTED"
        pedido.decided_at = timezone_now()
        if not aprovado:
            pedido.rejection_feedback = decisao.get("motivo", "")
        pedido.save(update_fields=["status", "decided_at", "rejection_feedback"])
        self._registrar_evento(
            session_id=str(pedido.session_id),
            turn=int(decisao.get("turn", 0)),
            tipo="aprovacao",
            no="agir",
            detalhe={"aprovado": aprovado, "motivo": decisao.get("motivo", "")},
        )

    def _registrar_evento(
        self, *, session_id, turn, tipo, no="", detalhe=None, custo=0, duracao_ms=None
    ):
        """Registra evento de rastreio resolvendo a sessão pelo id."""
        from agente_runtime.models import AgentSession

        try:
            sessao = AgentSession.objects.get(pk=session_id)
        except AgentSession.DoesNotExist:
            return None
        return registrar_evento(
            session=sessao,
            turn=turn,
            tipo=tipo,
            no=no,
            detalhe=detalhe,
            custo=custo,
            duracao_ms=duracao_ms,
        )


def timezone_now():
    """Retorna o instante atual no fuso da aplicação."""
    from django.utils import timezone

    return timezone.now()
