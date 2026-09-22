# TRACE: 008-alta-coesao-baixo-acoplamento | Helpers do react_loop: funções utilitárias extraídas | sha256:f2a3b4c5
"""Helpers do react_loop: funções utilitárias extraídas do arquivo monolítico original.

Mantém API idêntica para compatibilidade total.
"""

from __future__ import annotations

import logging
import time
import uuid
from decimal import Decimal
from typing import Annotated

from langgraph.graph import END
from langgraph.types import Command
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from typing_extensions import TypedDict

logger = logging.getLogger(__name__)


class EstadoReact(TypedDict):
    """Estado persistido do grafo react (com reducer de mensagens)."""

    messages: Annotated[list, "add_messages"]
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
    live_status: dict


def _requer_aprovacao(nome: str) -> bool:
    from ferramentas.toolbus import FerramentaNaoEncontrada, obter_ferramenta

    try:
        spec = obter_ferramenta(nome)
    except FerramentaNaoEncontrada:
        return False
    return spec.requer_aprovacao


def _estimar_custo(uso: dict, provider: str = "unknown", model_name: str = "unknown") -> float:
    from billing_byok.services.pricing import calcular_custo_llm

    usage = {
        "prompt_tokens": uso.get("input_tokens", 0),
        "completion_tokens": uso.get("output_tokens", 0),
        "cached_tokens": uso.get("cached_tokens", 0),
    }
    return calcular_custo_llm(provider, model_name, usage)


def _debitar(sessao, custo: float) -> None:
    sessao.debitar_custo(Decimal(str(custo)))


def _adicionar_step(live_status: dict, step_type: str, content: str, **kwargs) -> None:
    from datetime import datetime, timezone

    steps = live_status.setdefault("steps", [])
    step = {
        "seq": len(steps) + 1,
        "type": step_type,
        "ts": datetime.now(timezone.utc).isoformat(),
        "content": content,
    }
    step.update(kwargs)
    steps.append(step)

    phase = kwargs.get("phase")
    if phase is not None:
        live_status["phase"] = phase


def _salvar_live_status(sessao_id, live_status: dict) -> None:
    try:
        from agente_runtime.models import AgentSession

        sessao = AgentSession.objects.get(pk=sessao_id)
        state = dict(sessao.state_data or {})
        state["live_status"] = live_status
        sessao.state_data = state
        sessao.save(update_fields=["state_data"])
    except Exception:  # noqa: BLE001
        pass


def _para_mensagem(objeto):
    if isinstance(objeto, dict):
        role = objeto.get("role")
        if role == "assistant":
            tool_calls = objeto.get("tool_calls")
            if tool_calls:
                return AIMessage(
                    content=objeto.get("content", ""),
                    tool_calls=tool_calls,
                )
            return AIMessage(content=objeto.get("content", ""))
        if role == "tool":
            thought_signature = objeto.get("thought_signature")
            kwargs = {
                "content": objeto.get("content", ""),
                "tool_call_id": objeto.get("id", "0"),
            }
            if thought_signature:
                kwargs["additional_kwargs"] = {"thought_signature": thought_signature}
            return ToolMessage(**kwargs)
        return HumanMessage(content=objeto.get("content", ""))
    return objeto


def _serializar_estado(estado: dict) -> dict:
    dados = dict(estado)
    dados["messages"] = []
    for m in dados.get("messages", []):
        if getattr(m, "type", None) == "system":
            continue

        msg_dict = {
            "role": "assistant" if m.type == "ai" else ("tool" if m.type == "tool" else "user"),
            "content": getattr(m, "content", ""),
            "id": getattr(m, "tool_call_id", "") if m.type == "tool" else str(id(m)),
        }

        if m.type == "ai":
            tool_calls = getattr(m, "tool_calls", None)
            if tool_calls:
                msg_dict["tool_calls"] = tool_calls

        if m.type == "tool":
            additional_kwargs = getattr(m, "additional_kwargs", {})
            thought_signature = additional_kwargs.get("thought_signature")
            if thought_signature:
                msg_dict["thought_signature"] = thought_signature

        dados["messages"].append(msg_dict)
    return dados


def _extrair_raciocinio(resposta) -> str:
    rc = getattr(resposta, "reasoning_content", None)
    if rc:
        return str(rc)

    thinking = getattr(resposta, "thinking", None)
    if thinking:
        return str(thinking)

    content = getattr(resposta, "content", None)
    if isinstance(content, list):
        for bloco in content:
            if isinstance(bloco, dict) and bloco.get("type") == "thinking":
                return str(bloco.get("thinking", ""))

    return ""


def _extrair_prompt(estado: dict) -> str:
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
    try:
        from agente_runtime.models import AgentSession

        sessao = AgentSession.objects.get(pk=estado["session_id"])
    except Exception:  # noqa: BLE001
        return
    _registrar_io(sessao, estado.get("current_turn", 0), papel, conteudo, metadata)


def _verificar_artifacto(sessao, ultima_ai) -> None:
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


def _montar_system_message(sessao) -> str:
    template = sessao.agent_template
    partes = []

    # 1. Persona
    persona = ""
    if template.spec_json and isinstance(template.spec_json, dict):
        persona = template.spec_json.get("persona", "")
    if not persona:
        persona = template.persona_prompt or ""
    if not persona and template.role:
        persona = f"Voce e {template.name}, {template.role}."
    if persona:
        partes.append(persona)

    # 2. Objetivos
    if template.objetivos:
        partes.append(f"## Seus objetivos\n{template.objetivos}")

    # 3. Ferramentas (tools)
    from ferramentas.toolbus import _REGISTRO
    from ferramentas.rest_bridge import carregar_rest_tools

    tools_ativas = []
    allowlist = template.tool_allowlist or []

    for nome, spec in _REGISTRO.items():
        if spec.categoria == "mcp":
            continue
        if allowlist and nome not in allowlist:
            continue
        tools_ativas.append((nome, spec.descricao, spec.categoria))

    try:
        dept = template.department
        rest_specs = carregar_rest_tools(str(dept.tenant_id))
        for rs in rest_specs:
            if allowlist and rs.nome not in allowlist:
                continue
            tools_ativas.append((rs.nome, rs.descricao or rs.nome, "rest"))
    except Exception:
        pass

    if tools_ativas:
        linhas = []
        for nome, desc, cat in sorted(tools_ativas, key=lambda x: x[2]):
            linhas.append(f"- **{nome}** ({cat}): {desc}")
        partes.append(
            "## Suas ferramentas disponiveis\n"
            + "\n".join(linhas)
            + "\nUse essas ferramentas quando necessario. Elas ja estao vinculadas a voce."
        )

    # 4. MCPs
    mcps = template.mcp_servers.filter(is_active=True) if template.mcp_servers.exists() else []
    if mcps:
        linhas = []
        for mcp in mcps:
            proto = mcp.get_transport_type_display()
            status = mcp.get_health_status_display()
            linhas.append(f"- **{mcp.name}** ({proto}): {status}")
        partes.append(
            "## Servidores MCP conectados\n"
            + "\n".join(linhas)
            + "\nServidores MCP fornecem ferramentas externas via protocolo MCP."
        )

    # 5. Plugins
    from plugin.models import PluginTenantConfig
    dept = template.department
    plugs = PluginTenantConfig.objects.filter(
        tenant=dept.tenant, is_active=True, plugin__is_enabled=True
    ).select_related("plugin")
    if plugs:
        linhas = []
        for pc in plugs:
            p = pc.plugin
            comps = p.components.filter(is_active=True)
            comp_tipos = ", ".join(c.component_type for c in comps[:5])
            linhas.append(f"- **{p.display_name}** v{p.version}: {comp_tipos or 'sem componentes'}")
        partes.append(
            "## Plugins ativos\n"
            + "\n".join(linhas)
            + "\nPlugins estendem funcionalidades via Claude Code."
        )

    # 6. Skills
    from skills.models import AgentSkill
    skill_links = AgentSkill.objects.filter(
        agent_template=template, ativa=True
    ).select_related("skill")
    if skill_links:
        linhas = []
        for sl in skill_links:
            s = sl.skill
            primaria = " (primaria)" if sl.is_primary else ""
            linhas.append(f"- **{s.nome}** [{s.categoria}]{primaria}: {s.descricao[:100]}")
        partes.append(
            "## Habilidades (Skills)\n"
            + "\n".join(linhas)
            + "\nSkills sao conjuntos de instrucoes e fluxos para tarefas especificas."
        )

    # 7. Modelo LLM
    if template.model_config:
        mc = template.model_config
        partes.append(
            f"## Modelo\n"
            f"Voce roda no modelo **{mc.model_name}** via {mc.get_provider_display()}."
        )

    # 8. Regras de comportamento
    regras = []
    if template.gates_config and isinstance(template.gates_config, dict):
        max_t = template.gates_config.get("max_turns")
        if max_t:
            regras.append(f"Limite de {max_t} turnos por sessao.")
    if template.output_schema:
        regras.append("Responda no formato JSON conforme o schema configurado.")
    if regras:
        partes.append("## Regras\n" + "\n".join(f"- {r}" for r in regras))

    return "\n\n".join(partes) if partes else ""


def _recuperar_rag_se_aplicavel(sessao, consulta: str) -> tuple[str, dict | None]:
    template = sessao.agent_template
    rag_camadas = getattr(template, "rag_camadas", None)
    if not rag_camadas:
        return "", None
    try:
        from rag.servico import recuperar_contexto_agente
        inicio = time.monotonic()
        resultado = recuperar_contexto_agente(
            template,
            consulta,
            camadas=rag_camadas,
            max_chars=4000,
        )
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        contexto = resultado.get("contexto", "")
        info = {"duration_ms": duracao_ms, "chars": len(contexto)}
        if contexto:
            return (
                f"## Base de Conhecimento\nUse as informacoes abaixo para responder quando relevante:\n\n{contexto}",
                info,
            )
        return "", info
    except Exception as exc:  # noqa: BLE001
        logger.warning("[S:%s] RAG falha: %s", str(sessao.id)[:8], exc)
    return "", None


def _registrar_execucao_aprovacao(estado, exigidas):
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


def _persistir(runtime, sessao, resultado):
    from django.utils import timezone
    from agente_runtime.models import AgentSession

    sessao = AgentSession.objects.get(pk=sessao.pk)

    if "__interrupt__" in resultado:
        sessao.status = "WAITING_FOR_APPROVAL"
        sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
        sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
        dados = {k: v for k, v in resultado.items() if k != "__interrupt__"}
        sessao.state_data = _serializar_estado(dados)
        sessao.save(
            update_fields=["status", "current_turn", "accumulated_cost", "state_data"]
        )
        logger.info("[S:%s] Sessao congelada para aprovacao no turno %s", str(sessao.id)[:8], sessao.current_turn)
        return sessao.state_data

    # Determina status final:
    # - Se há __interrupt__ = WAITING_FOR_APPROVAL (já tratado acima)
    # - Se última mensagem AI tem tool_calls = aguardando execução (RUNNING)
    # - Se não tem tool_calls = agente finalizou resposta (COMPLETED)
    # - Se status explícito no resultado = usar esse
    status_resultado = resultado.get("status", "COMPLETED")
    if status_resultado == "RUNNING":
        # Verifica se há tool_calls pendentes na última AI message
        ultima_ai = next(
            (
                m for m in reversed(resultado.get("messages", []))
                if getattr(m, "type", "") == "ai"
            ),
            None,
        )
        if ultima_ai is not None and getattr(ultima_ai, "tool_calls", None):
            sessao.status = "RUNNING"
        else:
            # AI respondeu sem chamar tools = finalizou
            sessao.status = "COMPLETED"
    else:
        sessao.status = status_resultado
    sessao.current_turn = resultado.get("current_turn", sessao.current_turn)
    sessao.accumulated_cost = resultado.get("accumulated_cost", sessao.accumulated_cost)
    sessao.state_data = _serializar_estado(resultado)
    sessao.finished_at = (
        None if sessao.status == "RUNNING" else sessao.finished_at or timezone.now()
    )
    sessao.save(
        update_fields=["status", "current_turn", "accumulated_cost", "state_data", "finished_at"]
    )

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
            logger.info(
                "[S:%s] OUTPUT | %s",
                str(sessao.id)[:8], ultima_ai.content[:200],
            )
        _verificar_artifacto(sessao, ultima_ai)

    logger.info(
        "Sessao %s | status=%s | turno=%d/%d | custo=$%.4f",
        str(sessao.id)[:8], sessao.status, sessao.current_turn, sessao.max_turns, sessao.accumulated_cost,
    )
    return sessao.state_data