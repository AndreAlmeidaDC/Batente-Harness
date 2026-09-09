"""Runtime ``react_loop`` real com ToolNode, allowlist e gates de aprovação.

Executa o ciclo Perceber → Planejar → Agir → Observar usando um chat model
LangChain com ``bind_tools`` + ``ToolNode``. Ferramentas vêm do ToolBus
(allowlist imposta) e dos servidores MCP vinculados ao agente. Ações
mutáveis (ex.: ``comm_skill``) passam por gate de aprovação humana via
``interrupt()``, com retomada por ``Command(resume=...)``.

Sem chave de API configurada, a construção do modelo falha com
``RoteamentoError`` — a UI avisa e a sessão não é criada.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Annotated

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agente_runtime.grafo.checkpointer import configuracao_thread, obter_checkpointer
from agente_runtime.grafo.modelo import construir_chat_model
from billing_byok.services.roteador import RoteadorLLM, RoteamentoError
from typing_extensions import TypedDict

logger = logging.getLogger(__name__)


class EstadoReact(TypedDict):
    """Estado persistido do grafo react (com reducer de mensagens)."""

    messages: Annotated[list, add_messages]
    session_id: str
    tenant_id: str
    department_id: str | None
    employee_id: str
    current_turn: int
    max_turns: int
    accumulated_cost: float
    status: str
    pending_approval: bool
    aprovacao: dict | None


class RuntimeReact:
    """Executa sessões com o react_loop real (LLM + ToolNode + gates)."""

    def __init__(self, roteador=None, model_builder=None):
        self.roteador = roteador or RoteadorLLM()
        self.model_builder = model_builder or construir_chat_model

    # -- grafo --------------------------------------------------------------

    def construir_grafo(self, tools):
        def _agente(estado):
            """Chama o LLM com as ferramentas vinculadas e registra o uso."""
            try:
                modelo = self.model_builder(estado["tenant_id"], tools=tools)
            except RoteamentoError as exc:
                logger.warning("Sem modelo para a sessão %s: %s", estado["session_id"], exc)
                return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}
            inicio = time.monotonic()
            try:
                resposta = modelo.invoke(list(estado["messages"]))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Falha na chamada de LLM: %s", exc)
                return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            self._registrar_uso(estado, resposta, duracao_ms)
            return {
                "messages": [resposta],
                "current_turn": estado["current_turn"] + 1,
                "status": "RUNNING",
            }

        def _decidir(estado):
            """Rota para o gate de aprovação (tools) ou encerra o loop."""
            ultima = estado["messages"][-1]
            tem_tools = bool(getattr(ultima, "tool_calls", None))
            if tem_tools and estado["current_turn"] < estado["max_turns"]:
                return "gate"
            return END

        def _gate(estado):
            """Interrompe em aprovação humana quando uma tool mutável é chamada."""
            ultima = estado["messages"][-1]
            chamadas = list(getattr(ultima, "tool_calls", None) or [])
            exigidas = [
                c for c in chamadas if _requer_aprovacao(c.get("name", ""))
            ]
            if not exigidas:
                return {"aprovacao": None}

            aprovacao = self._registrar_execucao_aprovacao(estado, exigidas)
            _registrar_io_por_id(
                estado,
                "gate_input",
                "Ações mutáveis solicitadas: " + ", ".join(c["name"] for c in exigidas),
                metadata={"tools": [c["name"] for c in exigidas], "execution_request_ids": [d.get("request_id") for d in aprovacao]},
            )
            decisao = interrupt(
                {
                    "tipo": "aprovacao",
                    "session_id": estado["session_id"],
                    "turn": estado["current_turn"],
                    "descricao": (
                        "Ações mutáveis solicitadas: "
                        + ", ".join(c["name"] for c in exigidas)
                    ),
                    "execution_request_ids": [d.get("request_id") for d in aprovacao],
                    "requests": aprovacao,
                }
            )
            _registrar_io_por_id(
                estado,
                "gate_output",
                f"Decisão humana: {'aprovado' if decisao.get('aprovado') else 'rejeitado'}",
                metadata={"decisao": decisao},
            )
            if not decisao.get("aprovado"):
                negadas = {c["name"] for c in exigidas}
                permitidas = [c for c in chamadas if c.get("name") not in negadas]
                revisada = AIMessage(
                    content=ultima.content or "",
                    tool_calls=permitidas,
                    id=ultima.id,
                )
                return {"messages": [revisada], "aprovacao": decisao}
            return {"aprovacao": decisao}

        def _ferramenta(estado):
            """Executa as tool_calls inline na thread principal (auditoria Django)."""
            ultima = estado["messages"][-1]
            chamadas = list(getattr(ultima, "tool_calls", None) or [])
            por_nome = {t.name: t for t in tools}
            respostas = []
            for chamada in chamadas:
                nome = chamada.get("name", "")
                args = chamada.get("args", {})
                id_chamada = chamada.get("id", f"call_{uuid.uuid4().hex[:12]}")
                ferramenta = por_nome.get(nome)
                if ferramenta is None:
                    conteudo = f"Ferramenta não encontrada: {nome}"
                else:
                    try:
                        resultado = ferramenta.invoke(args)
                        conteudo = resultado if isinstance(resultado, str) else str(resultado)
                    except Exception as exc:  # noqa: BLE001
                        conteudo = f"Erro ao executar {nome}: {exc}"
                respostas.append(
                    ToolMessage(content=conteudo, tool_call_id=id_chamada, name=nome)
                )
            return {"messages": respostas}

        def _apos_gate(estado):
            """Após o gate: ferramenta se aprovado/desnecessário, fim se rejeitado."""
            decisao = estado.get("aprovacao") or {}
            if decisao and not decisao.get("aprovado"):
                return END
            return "ferramenta"

        builder = StateGraph(EstadoReact)
        builder.add_node("agente", _agente)
        builder.add_node("gate", _gate)
        builder.add_node("ferramenta", _ferramenta)
        builder.add_edge(START, "agente")
        builder.add_conditional_edges("agente", _decidir, {"gate": "gate", END: END})
        builder.add_conditional_edges("gate", _apos_gate, {"ferramenta": "ferramenta", END: END})
        builder.add_edge("ferramenta", "agente")
        return builder.compile(checkpointer=obter_checkpointer())

    # -- orquestração ---------------------------------------------------------

    def rodar(self, sessao, mensagem_inicial: str):
        """Inicia (ou continua) uma sessão react com uma mensagem do usuário."""
        from agente_runtime.ferramentas import montar_tools

        contexto = self._contexto(sessao)
        tools = montar_tools(sessao.agent_template, contexto)
        estado = self._estado_inicial(sessao, mensagem_inicial)
        _registrar_io(sessao, estado["current_turn"], "input", mensagem_inicial)
        grafo = self.construir_grafo(tools)
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(estado, config=config)
        return self._persistir(sessao, resultado)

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
        grafo = self.construir_grafo(tools)
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(Command(resume=decisao), config=config)
        return self._persistir(sessao, resultado)

    # -- estado ---------------------------------------------------------------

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

    def _estado_inicial(self, sessao, mensagem_inicial):
        estado = dict(sessao.state_data or {})
        mensagens = list(estado.pop("messages", [])) if isinstance(estado.get("messages"), list) else []
        objetos = [_para_mensagem(m) for m in mensagens if isinstance(m, dict)]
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
            }
        )
        return estado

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

    def _persistir(self, sessao, resultado):
        from django.utils import timezone

        if "__interrupt__" in resultado:
            sessao.status = "WAITING_FOR_APPROVAL"
            sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
            sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
            dados = {k: v for k, v in resultado.items() if k != "__interrupt__"}
            sessao.state_data = _serializar_estado(dados)
            sessao.save(
                update_fields=["status", "current_turn", "accumulated_cost", "state_data"]
            )
            logger.info("Sessão %s congelada para aprovação no turno %s", sessao.id, sessao.current_turn)
            return sessao.state_data

        sessao.status = resultado.get("status", "COMPLETED")
        if sessao.status == "RUNNING":
            sessao.status = "COMPLETED"
        sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
        sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
        sessao.state_data = _serializar_estado(resultado)
        sessao.finished_at = (
            None if sessao.status == "RUNNING" else sessao.finished_at or timezone.now()
        )
        sessao.save(
            update_fields=["status", "current_turn", "accumulated_cost", "state_data", "finished_at"]
        )

        # Registrar output final e verificar artifacto (explicabilidade + precisao)
        if sessao.status in ("COMPLETED", "FAILED"):
            ultima_ai = next(
                (
                    m for m in reversed(resultado.get("messages", []))
                    if getattr(m, "type", "") == "ai" and getattr(m, "content", "")
                ),
                None,
            )
            if ultima_ai is not None:
                _registrar_io(
                    sessao,
                    sessao.current_turn,
                    "output",
                    ultima_ai.content,
                    metadata={"status": sessao.status},
                )
            _verificar_artifacto(sessao, ultima_ai)

        logger.info(
            "Sessão %s finalizada com status %s no turno %s (custo %.6f)",
            sessao.id, sessao.status, sessao.current_turn, sessao.accumulated_cost,
        )
        return sessao.state_data

    # -- auditoria -------------------------------------------------------------

    def _registrar_uso(self, estado, resposta, duracao_ms):
        from agente_runtime.auditoria.registro import registrar_uso_llm
        from agente_runtime.models import AgentSession

        try:
            sessao = AgentSession.objects.get(pk=estado["session_id"])
        except AgentSession.DoesNotExist:
            return
        uso = getattr(resposta, "usage_metadata", None) or {}
        provider, config = self.roteador.resolver_provedor(estado["tenant_id"])
        modelo = config.byok_model_name if config else (provider or "desconhecido")

        # Extrair reasoning/thinking do LLM
        raciocinio = _extrair_raciocinio(resposta)

        # Extrair prompt e resposta para auditoria
        prompt_texto = _extrair_prompt(estado)
        resposta_texto = getattr(resposta, "content", "")
        if isinstance(resposta_texto, list):
            resposta_texto = " ".join(
                str(b.get("text", "")) if isinstance(b, dict) else str(b)
                for b in resposta_texto
            )

        # Explicabilidade (PL 2338): registra raciocinio ou resumo da decisao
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
            custo=_estimar_custo(uso),
            detalhe={
                "duracao_ms": duracao_ms,
                "prompt": prompt_texto,
                "resposta": resposta_texto,
                "raciocinio": raciocinio,
            },
        )
        _debitar(sessao, _estimar_custo(uso))


def _requer_aprovacao(nome: str) -> bool:
    from ferramentas.toolbus import FerramentaNaoEncontrada, obter_ferramenta

    try:
        spec = obter_ferramenta(nome)
    except FerramentaNaoEncontrada:
        return False
    return spec.requer_aprovacao


def _estimar_custo(uso: dict) -> float:
    prompt = uso.get("input_tokens", 0)
    output = uso.get("output_tokens", 0)
    return (prompt / 1_000_000) * 3 + (output / 1_000_000) * 15


def _debitar(sessao, custo: float) -> None:
    """Debita o custo na sessão convertendo para Decimal (campo DecimalField)."""
    from decimal import Decimal

    sessao.debitar_custo(Decimal(str(custo)))


def _para_mensagem(objeto):
    """Converte um dict de mensagem persistida em objeto LangChain."""
    if isinstance(objeto, dict):
        role = objeto.get("role")
        if role == "assistant":
            return AIMessage(content=objeto.get("content", ""))
        if role == "tool":
            return ToolMessage(content=objeto.get("content", ""), tool_call_id=objeto.get("id", "0"))
        return HumanMessage(content=objeto.get("content", ""))
    return objeto


def _serializar_estado(estado: dict) -> dict:
    """Serializa as mensagens para JSON (estado persistido)."""
    dados = dict(estado)
    dados["messages"] = [
        {
            "role": "assistant" if m.type == "ai" else ("tool" if m.type == "tool" else "user"),
            "content": getattr(m, "content", ""),
            "id": getattr(m, "tool_call_id", "") if m.type == "tool" else str(id(m)),
        }
        for m in dados.get("messages", [])
    ]
    return dados


def _extrair_raciocinio(resposta) -> str:
    """Extrai reasoning/thinking da resposta do LLM.

    Suporta:
    - DeepSeek: resposta.reasoning_content
    - Claude: resposta.thinking
    - Anthropic format: content[0].thinking
    """
    # DeepSeek
    rc = getattr(resposta, "reasoning_content", None)
    if rc:
        return str(rc)

    # Claude thinking
    thinking = getattr(resposta, "thinking", None)
    if thinking:
        return str(thinking)

    # Anthropic content array
    content = getattr(resposta, "content", None)
    if isinstance(content, list):
        for bloco in content:
            if isinstance(bloco, dict) and bloco.get("type") == "thinking":
                return str(bloco.get("thinking", ""))

    return ""


def _extrair_prompt(estado: dict) -> str:
    """Extrai o texto do prompt do estado (ultimas mensagens do usuario)."""
    messages = estado.get("messages", [])
    textos = []
    for msg in messages:
        if hasattr(msg, "content") and isinstance(msg.content, str):
            if hasattr(msg, "type") and msg.type == "human":
                textos.append(msg.content)
        elif isinstance(msg, dict):
            if msg.get("role") == "user":
                textos.append(msg.get("content", ""))
    return " | ".join(textos[-3:]) if textos else ""


def _registrar_io(sessao, turno: int, papel: str, conteudo: str, metadata: dict | None = None) -> None:
    """Grava um registro SessionIO (input/output/intermediate/gate).

    Nunca interrompe o fluxo do agente em caso de falha de auditoria.
    """
    if not conteudo:
        return
    try:
        from auditoria.models import SessionIO

        SessionIO.objects.create(
            session=sessao,
            turno=turno,
            papel=papel,
            conteudo=str(conteudo)[:10000],
            metadata=metadata or {},
        )
    except Exception:  # noqa: BLE001
        logger.debug("Falha ao gravar SessionIO (%s)", papel, exc_info=True)


def _registrar_io_por_id(estado: dict, papel: str, conteudo: str, metadata: dict | None = None) -> None:
    """Igual a _registrar_io, mas resolve a sessao a partir do estado do grafo."""
    try:
        from agente_runtime.models import AgentSession

        sessao = AgentSession.objects.get(pk=estado["session_id"])
    except Exception:  # noqa: BLE001
        return
    _registrar_io(sessao, estado.get("current_turn", 0), papel, conteudo, metadata)


def _verificar_artifacto(sessao, ultima_ai) -> None:
    """Roda o verificador configurado no agente e grava VerificationResult.

    Ativado por ``gates_config["verificacao"]["tipo"]`` (ex.: "lint_python").
    Agentes sem verificacao configurada permanecem inalterados.
    """
    gates = getattr(sessao.agent_template, "gates_config", None) or {}
    conf = gates.get("verificacao")
    if not conf or ultima_ai is None:
        return
    tipo = conf.get("tipo", "")
    try:
        from verificacao.models import VerificationResult
        from verificacao.verificadores import obter_verificador

        verificador = obter_verificador(tipo)
        if verificador is None:
            return
        status, detalhes = verificador.verificar(getattr(ultima_ai, "content", ""))
        VerificationResult.objects.create(
            session=sessao,
            turn=sessao.current_turn,
            artifact_type=tipo,
            artifact_ref=conf.get("descricao", tipo),
            status=status,
            details=detalhes,
        )
    except Exception:  # noqa: BLE001
        logger.debug("Falha ao verificar artifacto", exc_info=True)