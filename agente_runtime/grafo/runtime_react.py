# TRACE: 008-alta-coesao-baixo-acoplamento | RuntimeReact refatorado: GraphCache + BatchLiveStatus | sha256:d0e1f2a3
"""RuntimeReact refatorado: usa nodes class-based, GraphCache e BatchLiveStatus.

Mantém API pública idêntica para compatibilidade.
"""

from __future__ import annotations

import logging
import time
import weakref
from decimal import Decimal
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command

from agente_runtime.grafo.checkpointer import configuracao_thread, obter_checkpointer
from agente_runtime.grafo.modelo import construir_chat_model
from agente_runtime.grafo.graph_cache import GraphCache
from agente_runtime.grafo.live_status import BatchLiveStatus
from agente_runtime.grafo.nodes import (
    AgenteNode,
    GateNode,
    FerramentaNode,
    DecidirNode,
    AposGateNode,
)
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _extrair_raciocinio,
    _extrair_prompt,
    _montar_system_message,
    _persistir,
    _recuperar_rag_se_aplicavel,
    _registrar_io,
    _serializar_estado,
    _verificar_artifacto,
    _registrar_io_por_id,
    _registrar_execucao_aprovacao,
    _adicionar_step,
    _salvar_live_status,
    _para_mensagem,
    _debitar,
    _estimar_custo,
    _requer_aprovacao,
)
from billing_byok.services.roteador import RoteadorLLM, RoteamentoError

logger = logging.getLogger(__name__)


class RuntimeReact:
    """Executa sessões com o react_loop real (LLM + ToolNode + gates).

    Otimizações:
    - GraphCache: compila grafo 1x por fingerprint de tools
    - BatchLiveStatus: 1 DB write/turno (antes 12)
    - Class-based nodes: sem closures, testáveis isoladamente
    """

    def __init__(self, roteador=None, model_builder=None):
        self.roteador = roteador or RoteadorLLM()
        self.model_builder = model_builder or construir_chat_model

    @staticmethod
    def _custo(resposta, provider: str = "unknown", model_name: str = "unknown"):
        from billing_byok.services.pricing import calcular_custo_llm

        tokens = getattr(resposta, "usage_metadata", None) or {}
        usage = {
            "prompt_tokens": tokens.get("input_tokens", 0),
            "completion_tokens": tokens.get("output_tokens", 0),
            "cached_tokens": tokens.get("cached_tokens", 0),
        }
        return calcular_custo_llm(provider, model_name, usage)

    def _contexto(self, sessao):
        departamento = sessao.employee.department if sessao.employee else sessao.agent_template.department
        return {
            "session": sessao,
            "session_id": str(sessao.id),
            "turn": sessao.current_turn,
            "tenant_id": str(departamento.tenant_id),
            "department_id": str(departamento.id),
            "employee_id": str(sessao.employee_id) if sessao.employee_id else "",
        }

    def _estado_inicial(self, sessao, mensagem_inicial, live_status=None):
        estado = dict(sessao.state_data or {})
        mensagens = list(estado.pop("messages", [])) if isinstance(estado.get("messages"), list) else []
        objetos = [_para_mensagem(m) for m in mensagens if isinstance(m, dict)]

        live = live_status if live_status is not None else {"phase": "idle", "steps": []}

        if sessao.current_turn == 0:
            system_msg = self._montar_system_message(sessao)
            rag_ctx, rag_info = self._recuperar_rag_se_aplicavel(sessao, mensagem_inicial)

            if rag_info:
                from agente_runtime.grafo.react_loop import _adicionar_step, _salvar_live_status
                _adicionar_step(
                    live, "rag",
                    f"Recuperou contexto RAG ({rag_info['chars']} chars)",
                    phase="rag",
                    duration_ms=rag_info["duration_ms"],
                    chars=rag_info["chars"],
                    result="ok" if rag_info["chars"] > 0 else "vazio",
                )
                _salvar_live_status(str(sessao.id), live)

            if rag_ctx:
                system_msg = (system_msg or "") + "\n\n" + rag_ctx
            if system_msg:
                objetos.insert(0, SystemMessage(content=system_msg))

            from agente_runtime.grafo.react_loop import _adicionar_step, _salvar_live_status
            _adicionar_step(
                live, "prompt_assembly",
                "System prompt montado",
                phase="prompt_assembly",
                total_chars=len(system_msg) if system_msg else 0,
                has_rag=bool(rag_ctx),
            )
            _salvar_live_status(str(sessao.id), live)

        estado["live_status"] = live

        objetos.append(HumanMessage(content=mensagem_inicial))
        departamento = sessao.employee.department if sessao.employee else sessao.agent_template.department
        estado.update(
            {
                "session_id": str(sessao.id),
                "tenant_id": str(departamento.tenant_id),
                "department_id": str(departamento.id),
                "employee_id": str(sessao.employee_id) if sessao.employee_id else "",
                "messages": objetos,
                "current_turn": sessao.current_turn,
                "max_turns": sessao.max_turns,
                "accumulated_cost": float(sessao.accumulated_cost),
                "status": "RUNNING",
                "pending_approval": False,
                "aprovacao": None,
                "live_status": estado.get("live_status", {"phase": "idle", "steps": []}),
            }
        )
        return estado

    def _montar_system_message(self, sessao):
        return _montar_system_message(sessao)

    def _recuperar_rag_se_aplicavel(self, sessao, consulta: str):
        return _recuperar_rag_se_aplicavel(sessao, consulta)

    def rodar(self, sessao, mensagem_inicial: str):
        """Inicia (ou continua) uma sessão react com uma mensagem do usuário."""
        from agente_runtime.ferramentas import montar_tools

        contexto = self._contexto(sessao)
        tools = montar_tools(sessao.agent_template, contexto)

        # Live status limpo para nova mensagem
        live_status_fresh = BatchLiveStatus(str(sessao.id))

        # Carrega estado anterior mas com live_status limpo
        estado = self._estado_inicial(sessao, mensagem_inicial, live_status=live_status_fresh.get_live_status())

        _registrar_io(sessao, estado["current_turn"], "input", mensagem_inicial)

        logger.info("[S:%s] INPUT | %s", str(sessao.id)[:8], mensagem_inicial[:200])

        # Live status: input step
        live_status_fresh.add_step("input", mensagem_inicial[:200], phase="input")

        # Guardrail pre (verificado no task antes de chamar rodar)
        live_status_fresh.add_step(
            "guardrail_pre",
            "Guardrails aprovados (Gatekeeper + ObservadorCusto)",
            phase="guardrail_pre",
            result="aprovado",
        )

        # Obtém grafo do cache (compila 1x por fingerprint de tools + model_builder)
        grafo = GraphCache.get_or_build(tools, weakref.ref(self), self.model_builder)
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(estado, config=config)

        # Guardrail post
        status_resultado = resultado.get("status", "UNKNOWN")
        live_status_fresh.add_step(
            "guardrail_post",
            f"Pos-processamento: status={status_resultado}",
            phase="guardrail_post",
            result=status_resultado,
        )

        # Output step
        live_status_fresh.add_step("output", "Sessao finalizada", phase="done")

        # Flush live_status (1 DB write)
        live_status_fresh.flush()

        # Atualiza resultado com live_status final
        resultado["live_status"] = live_status_fresh.get_live_status()

        return _persistir(self, sessao, resultado)

    def retomar(self, sessao, decisao: dict):
        """Retoma uma sessão congelada em aprovação com a decisão humana."""
        from agente_runtime.ferramentas import montar_tools

        if decisao.get("execution_request_id"):
            from multi_tenant.services import ExecutionBroker

            request = ExecutionBroker().approve_request(
                execution_request_id=str(decisao["execution_request_id"]),
                approver=sessao.employee.user if sessao.employee else sessao.agent_template.employee.user if sessao.agent_template.employee else None,
                approved=bool(decisao.get("aprovado")),
                reason=str(decisao.get("motivo") or "Aprovação humana registrada."),
            )
            decisao = {**decisao, "status": request.get("status"), "reason": request.get("reason")}

        contexto = self._contexto(sessao)
        tools = montar_tools(sessao.agent_template, contexto)
        grafo = GraphCache.get_or_build(tools, weakref.ref(self), self.model_builder)
        config = configuracao_thread(str(sessao.id))

        # Live status para retomada
        live_status_fresh = BatchLiveStatus(str(sessao.id))
        live_status_fresh.add_step("resume", "Retomada após aprovação humana", phase="resume")

        resultado = grafo.invoke(Command(resume=decisao), config=config)

        # Output step
        live_status_fresh.add_step("output", "Sessao finalizada", phase="done")
        live_status_fresh.flush()

        resultado["live_status"] = live_status_fresh.get_live_status()
        return _persistir(self, sessao, resultado)

    # --- auditoria ---

    def _registrar_uso(self, estado, resposta, duracao_ms):
        from agente_runtime.auditoria.registro import registrar_uso_llm
        from agente_runtime.models import AgentSession

        try:
            sessao = AgentSession.objects.get(pk=estado["session_id"])
        except AgentSession.DoesNotExist:
            return

        uso = getattr(resposta, "usage_metadata", None) or {}
        provider, config = self.roteador.resolver_provedor(estado["tenant_id"])
        modelo = RoteadorLLM._extract_model_name(config) if config else (provider or "desconhecido")

        raciocinio = _extrair_raciocinio(resposta)
        prompt_texto = _extrair_prompt(estado)
        resposta_texto = getattr(resposta, "content", "")
        if isinstance(resposta_texto, list):
            resposta_texto = " ".join(
                str(b.get("text", "")) if isinstance(b, dict) else str(b)
                for b in resposta_texto
            )

        try:
            texto_intermediario = raciocinio or (
                f"Modelo {modelo} respondeu no turno {estado['current_turn']}: "
                f"{resposta_texto[:200]}"
            )
            _registrar_io(
                sessao,
                estado["current_turn"],
                "intermediate",
                texto_intermediario,
                metadata={
                    "modelo": modelo,
                    "provedor": provider,
                    "tokens_input": uso.get("input_tokens", 0),
                    "tokens_output": uso.get("output_tokens", 0),
                    "duracao_ms": duracao_ms,
                    "tem_raciocinio": bool(raciocinio),
                },
            )
        except Exception:  # noqa: BLE001
            logger.debug("Falha ao registrar SessionIO intermediate", exc_info=True)

        registrar_uso_llm(
            session=sessao,
            turn=estado["current_turn"],
            no="agente",
            tenant_id=estado["tenant_id"],
            department_id=estado.get("department_id"),
            provider=provider or "desconhecido",
            modelo=modelo or provider or "desconhecido",
            prompt_tokens=uso.get("input_tokens", 0),
            completion_tokens=uso.get("output_tokens", 0),
            custo=self._custo(uso, provider, modelo),
            detalhe={
                "duracao_ms": duracao_ms,
                "prompt": prompt_texto,
                "resposta": resposta_texto,
                "raciocinio": raciocinio,
            },
        )
        _debitar(sessao, self._custo(uso, provider, modelo))

    def _registrar_execucao_aprovacao(self, estado, exigidas):
        from multi_tenant.models import MachineInstance, PolicyRule, ResourceScope
        from multi_tenant.services import ExecutionBroker

        departamento = None
        tenant = None
        user = None
        if estado.get("department_id"):
            from multi_tenant.models import Department
            try:
                departamento = Department.objects.get(pk=estado["department_id"])
            except Department.DoesNotExist:
                departamento = None
        if estado.get("tenant_id"):
            from multi_tenant.models import Tenant
            try:
                tenant = Tenant.objects.get(pk=estado["tenant_id"])
            except Tenant.DoesNotExist:
                tenant = None
        if estado.get("employee_id"):
            from multi_tenant.models import Employee
            try:
                employee = Employee.objects.get(pk=estado["employee_id"])
                user = employee.user
            except Employee.DoesNotExist:
                user = None

        if not tenant or not departamento or not user:
            return []

        machine, _ = MachineInstance.objects.get_or_create(
            tenant=tenant,
            user=user,
            instance_key=f"runtime-{tenant.id}-{user.id}",
            defaults={"name": f"Runtime {user.username}"},
        )

        from ferramentas.toolbus import obter_ferramenta

        registros = []
        for chamada in exigidas:
            nome = chamada.get("name", "")
            args = chamada.get("args", {}) or {}
            tool_spec = obter_ferramenta(nome)
            scope, _ = ResourceScope.objects.get_or_create(
                tenant=tenant,
                resource_id=f"tool:{nome}:{tenant.id}",
                defaults={
                    "name": f"Execução do tool {nome}",
                    "scope_type": "local",
                    "path": f"/srv/{tenant.name.lower()}/tools/{nome}",
                    "allowed_departments": [departamento.name],
                    "allowed_actions": [nome, "write", "read"],
                    "allow_read": True,
                    "allow_write": True,
                },
            )
            PolicyRule.objects.get_or_create(
                tenant=tenant,
                resource_scope=scope,
                department=departamento,
                machine=machine,
                action=nome,
                defaults={
                    "decision": "require_approval" if tool_spec.requer_aprovacao else "allow",
                    "risk_level": "high" if tool_spec.requer_aprovacao else "low",
                    "reason": (
                        "Ação mutável que exige aprovação humana."
                        if tool_spec.requer_aprovacao
                        else "Ação permitida dentro do escopo local do departamento."
                    ),
                },
            )
            resposta = ExecutionBroker().dispatch(
                tenant=tenant,
                user=user,
                department=departamento,
                machine=machine,
                action=nome,
                resource_scope=scope,
                payload={"tool": nome, "args": args, "session_id": estado.get("session_id")},
            )
            registros.append({"tool": nome, "status": resposta.get("status"), "request_id": resposta.get("request_id"), "reason": resposta.get("reason")})
        return registros