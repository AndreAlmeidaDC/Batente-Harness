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
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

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
    live_status: dict


class RuntimeReact:
    """Executa sessões com o react_loop real (LLM + ToolNode + gates)."""

    def __init__(self, roteador=None, model_builder=None):
        self.roteador = roteador or RoteadorLLM()
        self.model_builder = model_builder or construir_chat_model

    @staticmethod
    def _custo(resposta, provider: str = "unknown", model_name: str = "unknown"):
        """Estima o custo da chamada a partir do uso de tokens.

        Usa a tabela ModelPricing para cálculo preciso. Fallback: $3/$15 por 1M tokens.
        """
        from billing_byok.services.pricing import calcular_custo_llm

        tokens = getattr(resposta, "usage_metadata", None) or {}
        usage = {
            "prompt_tokens": tokens.get("input_tokens", 0),
            "completion_tokens": tokens.get("output_tokens", 0),
            "cached_tokens": tokens.get("cached_tokens", 0),
        }
        return calcular_custo_llm(provider, model_name, usage)

    # -- grafo --------------------------------------------------------------

    def construir_grafo(self, tools):
        def _agente(estado):
            """Chama o LLM com as ferramentas vinculadas e registra o uso."""
            import time as _time
            session_id = estado["session_id"][:8]
            turno = estado["current_turn"]

            try:
                modelo = self.model_builder(estado["tenant_id"], tools=tools)
            except RoteamentoError as exc:
                logger.warning("[S:%s] Sem modelo disponivel: %s", session_id, exc)
                return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}

            # Retry automatico para erros transitorios (503, 429, 500, 502)
            max_tentativas = 3
            ultimo_erro = None

            # Step de thinking/loop antes do LLM
            live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
            _adicionar_step(
                live, "thinking",
                f"Turno {turno}: LLM processando {len(estado['messages'])} mensagens...",
                phase="thinking",
                turn=turno,
                message_count=len(estado["messages"]),
            )
            _salvar_live_status(session_id, live)

            for tentativa in range(max_tentativas):
                inicio = time.monotonic()
                try:
                    resposta = modelo.invoke(list(estado["messages"]))
                    duracao_ms = int((time.monotonic() - inicio) * 1000)
                    self._registrar_uso(estado, resposta, duracao_ms)

                    # Extrair provider e model_name para cálculo de custo
                    model_info = getattr(resposta, "response_metadata", {})
                    provider_name = model_info.get("provider", "unknown")
                    model_name_resposta = model_info.get("model_name", "unknown")
                    custo = self._custo(resposta, provider_name, model_name_resposta)

                    # Log compacto do sucesso
                    tokens_in = getattr(resposta, "usage_metadata", {}).get("input_tokens", 0)
                    tokens_out = getattr(resposta, "usage_metadata", {}).get("output_tokens", 0)
                    has_tools = bool(getattr(resposta, "tool_calls", None))
                    logger.info(
                        "[S:%s] LLM ok | turno=%d | %dms | %d+%d tokens | custo=$%.4f | tools=%s",
                        session_id, turno, duracao_ms, tokens_in, tokens_out, custo, has_tools,
                    )

                    # Step LLM no live_status
                    live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
                    tool_calls_list = [tc.get("name", "") for tc in (getattr(resposta, "tool_calls", None) or [])]
                    model_name = getattr(resposta, "response_metadata", {}).get("model_name", "LLM")
                    # Monta descricao detalhada do step LLM
                    desc_llm = f"LLM respondeu no turno {turno}"
                    if tool_calls_list:
                        desc_llm += f" | chamou: {', '.join(tool_calls_list)}"
                    _adicionar_step(
                        live, "llm",
                        desc_llm,
                        phase="llm",
                        model=model_name,
                        duration_ms=duracao_ms,
                        input_tokens=tokens_in,
                        output_tokens=tokens_out,
                        tool_calls=tool_calls_list,
                        has_tools=has_tools,
                    )
                    _salvar_live_status(session_id, live)

                    return {
                        "messages": [resposta],
                        "current_turn": turno + 1,
                        "accumulated_cost": estado["accumulated_cost"] + custo,
                        "status": "RUNNING",
                    }
                except Exception as exc:  # noqa: BLE001
                    ultimo_erro = exc
                    erro_str = str(exc)
                    # Erros transitorios: 503, 429, 500, 502, timeout, e erros comuns de LLM
                    eh_transitorio = any(
                        cod in erro_str.lower()
                        for cod in [
                            "503", "429", "500", "502",
                            "timeout", "timed out", "deadline exceeded",
                            "unavailable", "overloaded", "rate limit",
                            "resource exhausted", "service unavailable",
                            "internal error", "deadline_exceeded",
                        ]
                    )
                    if eh_transitorio and tentativa < max_tentativas - 1:
                        delay = 2 ** tentativa  # 1s, 2s, 4s
                        logger.warning(
                            "[S:%s] LLM erro transitorio (tentativa %d/%d): %s | retry em %ds",
                            session_id, tentativa + 1, max_tentativas, exc, delay,
                        )
                        _time.sleep(delay)
                        continue
                    logger.warning("[S:%s] LLM falha: %s", session_id, exc)
                    return {"status": "FAILED", "aprovacao": {"erro": erro_str}}

            # Todas as tentativas falharam
            logger.error("[S:%s] LLM falhou apos %d tentativas: %s", session_id, max_tentativas, ultimo_erro)
            return {"status": "FAILED", "aprovacao": {"erro": str(ultimo_erro)}}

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

            # Step gate no live_status
            live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
            _adicionar_step(
                live, "gate",
                f"Gate: {', '.join(c['name'] for c in exigidas)} -> {'aprovado' if decisao.get('aprovado') else 'rejeitado'}",
                phase="gate",
                tools=[c["name"] for c in exigidas],
                result="approved" if decisao.get("aprovado") else "rejected",
            )
            _salvar_live_status(estado["session_id"], live)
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
            live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
            for chamada in chamadas:
                nome = chamada.get("name", "")
                args = chamada.get("args", {})
                id_chamada = chamada.get("id", f"call_{uuid.uuid4().hex[:12]}")
                # Gemini: extrair thought_signature para echo de volta
                thought_signature = chamada.get("thought_signature")
                ferramenta = por_nome.get(nome)
                inicio_tool = time.monotonic()
                if ferramenta is None:
                    conteudo = f"Ferramenta não encontrada: {nome}"
                else:
                    try:
                        resultado = ferramenta.invoke(args)
                        conteudo = resultado if isinstance(resultado, str) else str(resultado)
                    except Exception as exc:  # noqa: BLE001
                        conteudo = f"Erro ao executar {nome}: {exc}"
                duracao_tool = int((time.monotonic() - inicio_tool) * 1000)

                # Log da execucao da tool com input/output
                is_mcp = nome.startswith("mcp_") or nome.startswith("mcp.")
                tag_tool = "MCP" if is_mcp else "TOOL"
                logger.info(
                    "[S:%s] %s %s | %dms | args=%s | resultado=%d chars",
                    estado["session_id"][:8], tag_tool, nome, duracao_tool,
                    str(args)[:100], len(conteudo),
                )

                # Step tool no live_status
                erro = "Erro" in conteudo or "não encontrada" in conteudo
                status_tool = "erro" if erro else "ok"
                _adicionar_step(
                    live, "tool",
                    f"Executou {nome} -> {status_tool} ({len(conteudo)} chars)",
                    phase="tool",
                    tool_name=nome,
                    duration_ms=duracao_tool,
                    result_chars=len(conteudo),
                    result_preview=conteudo[:150],
                    result=status_tool,
                )
                _salvar_live_status(estado["session_id"], live)

                # Criar ToolMessage com thought_signature se disponível (Gemini)
                tool_msg_kwargs = {
                    "content": conteudo,
                    "tool_call_id": id_chamada,
                    "name": nome,
                }
                if thought_signature:
                    # Gemini requer thought_signature no ToolMessage
                    tool_msg_kwargs["additional_kwargs"] = {
                        "thought_signature": thought_signature
                    }
                respostas.append(ToolMessage(**tool_msg_kwargs))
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

        # Reseta live_status para cada nova mensagem (só passo da sessão atual)
        live_status_fresh = {"phase": "idle", "steps": []}

        # Carrega estado anterior mas com live_status limpo
        estado = self._estado_inicial(sessao, mensagem_inicial, live_status=live_status_fresh)

        _registrar_io(sessao, estado["current_turn"], "input", mensagem_inicial)

        # Log do input do usuario
        logger.info(
            "[S:%s] INPUT | %s",
            str(sessao.id)[:8], mensagem_inicial[:200],
        )

        # Step de input no live_status
        live = estado["live_status"]
        _adicionar_step(live, "input", mensagem_inicial[:200], phase="input")
        _salvar_live_status(str(sessao.id), live)

        # Step de guardrail_pre (verificado no task antes de chamar rodar)
        _adicionar_step(
            live, "guardrail_pre",
            "Guardrails aprovados (Gatekeeper + ObservadorCusto)",
            phase="guardrail_pre",
            result="aprovado",
        )
        _salvar_live_status(str(sessao.id), live)

        grafo = self.construir_grafo(tools)
        config = configuracao_thread(str(sessao.id))
        resultado = grafo.invoke(estado, config=config)

        # Step de guardrail_post (verificacao pos-processamento)
        status_resultado = resultado.get("status", "UNKNOWN")
        _adicionar_step(
            live, "guardrail_post",
            f"Pos-processamento: status={status_resultado}",
            phase="guardrail_post",
            result=status_resultado,
        )

        # Step de output no live_status
        _adicionar_step(live, "output", "Sessao finalizada", phase="done")
        _salvar_live_status(str(sessao.id), live)
        resultado["live_status"] = live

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

    def _estado_inicial(self, sessao, mensagem_inicial, live_status=None):
        estado = dict(sessao.state_data or {})
        mensagens = list(estado.pop("messages", [])) if isinstance(estado.get("messages"), list) else []
        objetos = [_para_mensagem(m) for m in mensagens if isinstance(m, dict)]

        # Usa live_status fornecido ou cria novo (não carrega do banco)
        live = live_status if live_status is not None else {"phase": "idle", "steps": []}

        # Injeta SystemMessage apenas no primeiro turno
        if sessao.current_turn == 0:
            system_msg = self._montar_system_message(sessao)
            # Injeta contexto RAG se o agente tem camadas configuradas
            rag_ctx, rag_info = self._recuperar_rag_se_aplicavel(sessao, mensagem_inicial)

            # Step RAG no live_status
            if rag_info:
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

            # Step prompt_assembly no live_status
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
        """Monta o SystemMessage completo com persona e todas as capabilities.

        Secoes incluidas: persona, objetivos, ferramentas, MCPs, plugins,
        skills, modelo LLM e regras de comportamento.

        Agendamentos (rotinas cron) NAO sao incluidos - sao executados
        pelo Celery beat independentemente do contexto de conversa.
        """
        template = sessao.agent_template
        partes = []

        # ── 1. Persona ──────────────────────────────────────────────
        persona = ""
        if template.spec_json and isinstance(template.spec_json, dict):
            persona = template.spec_json.get("persona", "")
        if not persona:
            persona = template.persona_prompt or ""
        if not persona and template.role:
            persona = f"Voce e {template.name}, {template.role}."
        if persona:
            partes.append(persona)

        # ── 2. Objetivos ───────────────────────────────────────────
        if template.objetivos:
            partes.append(f"## Seus objetivos\n{template.objetivos}")

        # ── 3. Ferramentas (tools) ─────────────────────────────────
        from ferramentas.toolbus import _REGISTRO
        from ferramentas.rest_bridge import carregar_rest_tools

        tools_ativas = []
        allowlist = template.tool_allowlist or []

        # Tools built-in
        for nome, spec in _REGISTRO.items():
            if spec.categoria == "mcp":
                continue
            if allowlist and nome not in allowlist:
                continue
            tools_ativas.append((nome, spec.descricao, spec.categoria))

        # Tools REST do tenant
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

        # ── 4. MCPs (servidores externos) ──────────────────────────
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

        # ── 5. Plugins ─────────────────────────────────────────────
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

        # ── 6. Skills (habilidades reutilizaveis) ──────────────────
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

        # ── 7. Modelo LLM ─────────────────────────────────────────
        if template.model_config:
            mc = template.model_config
            partes.append(
                f"## Modelo\n"
                f"Voce roda no modelo **{mc.model_name}** via {mc.get_provider_display()}."
            )

        # ── 8. Regras de comportamento ─────────────────────────────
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

    def _recuperar_rag_se_aplicavel(self, sessao, consulta: str) -> tuple[str, dict | None]:
        """Recupera contexto RAG se o agente tem camadas configuradas.

        Returns:
            Tupla de (contexto_rag, info_dict). info_dict contem
            duration_ms e chars quando RAG foi executado, None caso contrario.
        """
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

        from agente_runtime.models import AgentSession

        # Recarrega do banco para pegar accumulated_cost atualizado por _debitar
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

        sessao.status = resultado.get("status", "COMPLETED")
        if sessao.status == "RUNNING":
            if sessao.current_turn < sessao.max_turns:
                sessao.status = "RUNNING"
            else:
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
                # Log do output do assistente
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
        modelo = RoteadorLLM._extract_model_name(config) if config else (provider or "desconhecido")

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
            completion_tokens=uso.get("completion_tokens", 0),
            custo=_estimar_custo(uso, provider, modelo),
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


def _estimar_custo(uso: dict, provider: str = "unknown", model_name: str = "unknown") -> float:
    """Estima o custo a partir de um dicionário de uso de tokens.

    Usa a tabela ModelPricing para cálculo preciso. Fallback: $3/$15 por 1M tokens.
    """
    from billing_byok.services.pricing import calcular_custo_llm

    usage = {
        "prompt_tokens": uso.get("input_tokens", 0),
        "completion_tokens": uso.get("output_tokens", 0),
        "cached_tokens": uso.get("cached_tokens", 0),
    }
    return calcular_custo_llm(provider, model_name, usage)


def _debitar(sessao, custo: float) -> None:
    """Debita o custo na sessão convertendo para Decimal (campo DecimalField)."""
    from decimal import Decimal

    sessao.debitar_custo(Decimal(str(custo)))


def _adicionar_step(live_status: dict, step_type: str, content: str, **kwargs) -> None:
    """Adiciona um step ao live_status para rastreamento do ciclo react.

    Cada step representa uma etapa do processamento: input, guardrail_pre,
    rag, prompt_assembly, llm, tool, gate, guardrail_post, output.

    Args:
        live_status: Dict mutavel com phase e steps.
        step_type: Tipo do step (input, llm, tool, rag, gate, output, etc.).
        content: Descricao textual do step.
        **kwargs: Dados extras (model, duration_ms, tokens, etc.).
    """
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

    # Atualiza phase se fornecido
    phase = kwargs.get("phase")
    if phase is not None:
        live_status["phase"] = phase


def _salvar_live_status(sessao_id, live_status: dict) -> None:
    """Salva o live_status no banco para que o polling AJAX veja em tempo real.

    Faz um update parcial no state_data sem mexer nas messages nem em outros campos.
    """
    try:
        from agente_runtime.models import AgentSession
        from agente_runtime.grafo.react_loop import _serializar_estado

        sessao = AgentSession.objects.get(pk=sessao_id)
        state = dict(sessao.state_data or {})
        state["live_status"] = live_status
        sessao.state_data = state
        sessao.save(update_fields=["state_data"])
    except Exception:  # noqa: BLE001
        pass


def _para_mensagem(objeto):
    """Converte um dict de mensagem persistida em objeto LangChain."""
    if isinstance(objeto, dict):
        role = objeto.get("role")
        if role == "assistant":
            # Preservar tool_calls com thought_signature (Gemini)
            tool_calls = objeto.get("tool_calls")
            if tool_calls:
                return AIMessage(
                    content=objeto.get("content", ""),
                    tool_calls=tool_calls,
                )
            return AIMessage(content=objeto.get("content", ""))
        if role == "tool":
            # Preservar thought_signature se disponível (Gemini)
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
    """Serializa as mensagens para JSON (estado persistido).

    Ignora SystemMessage (prompt do sistema) para não vazar no chat.
    Preserva tool_calls com thought_signature (Gemini).
    """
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

        # Preservar tool_calls com thought_signature (Gemini)
        if m.type == "ai":
            tool_calls = getattr(m, "tool_calls", None)
            if tool_calls:
                msg_dict["tool_calls"] = tool_calls

        # Preservar thought_signature em ToolMessages
        if m.type == "tool":
            additional_kwargs = getattr(m, "additional_kwargs", {})
            thought_signature = additional_kwargs.get("thought_signature")
            if thought_signature:
                msg_dict["thought_signature"] = thought_signature

        dados["messages"].append(msg_dict)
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