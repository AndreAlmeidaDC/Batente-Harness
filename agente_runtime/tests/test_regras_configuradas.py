# TRACE: 008-alta-coesao-baixo-acoplamento | Testes das regras configuradas aplicadas no grafo real (T148). | sha256:a15fcc6f
"""Testes das regras configuradas aplicadas no grafo real (T148).

Cobertura:
- ``_validar_output_schema`` (JSON Schema, schema flat, cercas de bloco)
- ``regras_configuradas`` (cap de ``max_turns``, transporte de regras)
- ``_aplicar_regras_finais`` (violação, bloqueio, output_schema observacional)
- Guarda de orçamento do ``AgenteNode`` (anti-runaway de custo)
- ``gates_config`` em forma lista não derruba o pós-processo

Nenhum teste roda nesta etapa — validação conjunta ao final.
"""

from __future__ import annotations

import weakref

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agente_runtime.grafo.nodes.agente_node import AgenteNode
from agente_runtime.grafo.react_loop_helpers import (
    _aplicar_regras_finais,
    _validar_output_schema,
    _verificar_artifacto,
)
from agente_runtime.grafo.runtime_react import regras_configuradas
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent
from multi_tenant.models import Department, Tenant


@pytest.fixture
def cenario(db):
    tenant = Tenant.objects.create(name="PME Regras")
    depto = Department.objects.create(tenant=tenant, name="Operações")
    template = AgentTemplate.objects.create(
        department=depto,
        name="Agente Regras",
        life_status="ATIVO",
        gates_config={
            "max_turns": 5,
            "requirement": {
                "tipo": "requirement",
                "texto": "fale em português",
                "acao_se_violar": "avisar",
            },
        },
        output_schema={
            "type": "object",
            "required": ["resposta"],
            "properties": {"resposta": {"type": "string"}},
        },
    )
    sessao = AgentSession.objects.create(agent_template=template, max_turns=15)
    return {"tenant": tenant, "depto": depto, "template": template, "sessao": sessao}


def _resultado(conteudo: str, **extras) -> dict:
    base = {
        "messages": [AIMessage(content=conteudo)],
        "live_status": {"phase": "idle", "steps": []},
        "status": "COMPLETED",
    }
    base.update(extras)
    return base


class TestValidarOutputSchema:
    """Validação determinística da resposta contra o output_schema."""

    def test_resposta_valida_retorna_vazio(self):
        schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}}
        assert _validar_output_schema(schema, '{"a": "ok"}') == []

    def test_campo_obrigatorio_ausente(self):
        schema = {"required": ["a", "b"], "properties": {"a": {"type": "string"}}}
        erros = _validar_output_schema(schema, '{"a": "ok"}')
        assert any("b" in e for e in erros)

    def test_tipo_incorreto(self):
        schema = {"required": ["a"], "properties": {"a": {"type": "string"}}}
        erros = _validar_output_schema(schema, '{"a": 7}')
        assert any("tipo esperado" in e for e in erros)

    def test_cerca_de_bloco_e_validada(self):
        schema = {"required": ["a"], "properties": {"a": {"type": "string"}}}
        assert _validar_output_schema(schema, '```json\n{"a": "ok"}\n```') == []

    def test_json_invalido(self):
        assert _validar_output_schema({"required": []}, "não é json")

    def test_json_nao_objeto(self):
        assert _validar_output_schema({"required": []}, "[1, 2]")

    def test_schema_flat_infere_tipos(self):
        schema = {"resposta": "texto", "total": 1, "ativo": True}
        assert _validar_output_schema(schema, '{"resposta": "x", "total": 2, "ativo": false}') == []
        erros = _validar_output_schema(schema, '{"resposta": "x", "total": "2", "ativo": false}')
        assert any("total" in e for e in erros)

    def test_bool_nao_passa_como_integer(self):
        schema = {"required": ["n"], "properties": {"n": {"type": "integer"}}}
        erros = _validar_output_schema(schema, '{"n": true}')
        assert any("integer" in e for e in erros)

    def test_schema_vazio_nao_valida(self):
        assert _validar_output_schema({}, "qualquer coisa") == []


class TestRegrasConfiguradas:
    """Transporte das regras do template para o estado do grafo."""

    def test_cap_de_max_turns_pelo_template(self, cenario):
        """Turnos pararam de ser trava rigida capada pelo template.

        ``max_turns`` e o teto absoluto de seguranca da sessao (rede contra
        loop infinito), nao o orçamento por input. O controle por input e o
        aviso nao-bloqueante ``limite_aviso_turnos``.
        """
        regras = regras_configuradas(cenario["sessao"])
        assert regras["max_turns"] == 15  # teto absoluto da sessao, nao capado pelo template

    def test_sem_config_usa_max_turns_da_sessao(self, cenario):
        cenario["sessao"].agent_template.gates_config = {}
        regras = regras_configuradas(cenario["sessao"])
        assert regras["max_turns"] == 15

    def test_limite_aviso_turnos_vem_do_spec_json(self, cenario):
        """Admin configura a trava de aviso (nao bloqueante) no template."""
        cenario["template"].spec_json = {"limites": {"limite_aviso_turnos": 20}}
        cenario["template"].save(update_fields=["spec_json"])
        regras = regras_configuradas(cenario["sessao"])
        assert regras["limite_aviso_turnos"] == 20

    def test_sem_limite_aviso_eh_none_sem_trava(self, cenario):
        """Começa sem trava: sem limite_aviso_turnos significa sem aviso por input."""
        regras = regras_configuradas(cenario["sessao"])
        assert regras["limite_aviso_turnos"] is None

    def test_campo_da_sessao_sobrescreve_spec_json(self, cenario):
        """O campo da sessao tem prioridade sobre o spec_json (edicao por sessao)."""
        cenario["sessao"].limite_aviso_turnos = 7
        cenario["sessao"].save(update_fields=["limite_aviso_turnos"])
        cenario["template"].spec_json = {"limites": {"limite_aviso_turnos": 20}}
        cenario["template"].save(update_fields=["spec_json"])
        regras = regras_configuradas(cenario["sessao"])
        assert regras["limite_aviso_turnos"] == 7

    def test_extrai_regras_e_acao(self, cenario):
        regras = regras_configuradas(cenario["sessao"])
        assert regras["regras_requisitos"] == ["fale em português"]
        assert regras["acao_requisito"] == "avisar"

    def test_budget_limit_como_float(self, cenario):
        assert regras_configuradas(cenario["sessao"])["budget_limit"] == 10.0

    def test_gates_config_lista_ignora_regras(self, cenario):
        cenario["sessao"].agent_template.gates_config = [
            {"nome": "aprovacao", "tipo": "aprovacao", "exigido": True}
        ]
        regras = regras_configuradas(cenario["sessao"])
        assert regras["regras_requisitos"] == []
        assert regras["acao_requisito"] == "avisar"
        assert regras["max_turns"] == 15

    def test_output_schema_nao_dict_vira_none(self, cenario):
        cenario["sessao"].agent_template.output_schema = ["x"]
        assert regras_configuradas(cenario["sessao"])["output_schema"] is None


class TestAplicarRegrasFinais:
    """Requirements e output_schema aplicados no pós-processo de _persistir."""

    def test_violacao_registra_contador_e_step(self, cenario):
        sessao = cenario["sessao"]
        resultado = _resultado(
            "Hello! How can I help you?",
            regras_requisitos=["fale em português"],
            acao_requisito="avisar",
        )
        status = _aplicar_regras_finais(sessao, resultado, "COMPLETED")
        assert status == "COMPLETED"
        sessao.refresh_from_db()
        assert sessao.requirement_violations == 1
        tipos = [s["type"] for s in resultado["live_status"]["steps"]]
        assert "gate" in tipos
        assert AgentTraceEvent.objects.filter(no="requirement_violation").exists()

    def test_acao_bloquear_reclassifica_para_failed(self, cenario):
        resultado = _resultado(
            "Hello! How can I help you?",
            regras_requisitos=["fale em português"],
            acao_requisito="bloquear",
        )
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "COMPLETED")
        assert status == "FAILED"
        assert resultado["terminal_motivo"] == "requisito de comportamento violado"

    def test_resposta_conforme_mantem_status(self, cenario):
        resultado = _resultado(
            "Olá! Como posso ajudar?",
            regras_requisitos=["fale em português"],
            acao_requisito="avisar",
        )
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "COMPLETED")
        assert status == "COMPLETED"
        cenario["sessao"].refresh_from_db()
        assert cenario["sessao"].requirement_violations == 0

    def test_sem_regras_no_estado_fallback_no_template(self, cenario):
        resultado = _resultado("Olá! Como posso ajudar?")
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "COMPLETED")
        assert status == "COMPLETED"
        cenario["sessao"].refresh_from_db()
        assert cenario["sessao"].requirement_violations == 0

    def test_output_schema_invalido_fica_observacional(self, cenario):
        resultado = _resultado(
            "resposta em texto livre",
            regras_requisitos=[],
            acao_requisito="avisar",
        )
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "COMPLETED")
        assert status == "COMPLETED"
        tipos = [s["type"] for s in resultado["live_status"]["steps"]]
        assert "output_schema" in tipos
        assert AgentTraceEvent.objects.filter(no="output_schema").exists()

    def test_status_failed_pre_existente_nao_valida(self, cenario):
        resultado = _resultado(
            "Hello! How can I help you?",
            regras_requisitos=["fale em português"],
            acao_requisito="bloquear",
        )
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "FAILED")
        assert status == "FAILED"
        assert "terminal_motivo" not in resultado

    def test_resposta_com_tool_calls_pendente_nao_valida(self, cenario):
        ai = AIMessage(
            content="Hello! How can I help you?",
            tool_calls=[{"name": "buscar", "args": {}, "id": "tc1"}],
        )
        resultado = {
            "messages": [ai],
            "live_status": {"phase": "idle", "steps": []},
            "regras_requisitos": ["fale em português"],
            "acao_requisito": "bloquear",
        }
        status = _aplicar_regras_finais(cenario["sessao"], resultado, "RUNNING")
        assert status == "RUNNING"

    def test_gates_config_lista_nao_derruba_pos_processo(self, cenario):
        cenario["template"].gates_config = [{"nome": "gate", "tipo": "aprovacao"}]
        cenario["template"].save(update_fields=["gates_config"])
        sessao = AgentSession.objects.create(agent_template=cenario["template"], max_turns=15)
        resultado = _resultado("Hello! How can I help you?")
        status = _aplicar_regras_finais(sessao, resultado, "COMPLETED")
        assert status == "COMPLETED"

    def test_verificar_artifacto_ignora_gates_config_lista(self, cenario):
        cenario["template"].gates_config = [{"nome": "gate", "tipo": "aprovacao"}]
        cenario["template"].save(update_fields=["gates_config"])
        sessao = AgentSession.objects.create(agent_template=cenario["template"], max_turns=15)
        _verificar_artifacto(sessao, AIMessage(content="resposta"))


class _RuntimeQueExplode:
    """Runtime que falha se o model_builder for chamado (guarda anti-runaway)."""

    def __init__(self):
        self.chamadas = 0

    def model_builder(self, tenant_id, tools=None, agent_template_id=None):
        self.chamadas += 1
        raise AssertionError("model_builder não deveria ser chamado")


class _ModeloOk:
    def invoke(self, mensagens):
        return AIMessage(content="ok")


class _RuntimeOk(_RuntimeQueExplode):
    def model_builder(self, tenant_id, tools=None, agent_template_id=None):
        self.chamadas += 1
        return _ModeloOk()


def _estado_guarda(custo: float, limite: float) -> dict:
    return {
        "session_id": "sessao-fake",
        "tenant_id": "tenant-fake",
        "current_turn": 1,
        "max_turns": 15,
        "accumulated_cost": custo,
        "budget_limit": limite,
        "messages": [HumanMessage(content="oi")],
        "live_status": {"phase": "idle", "steps": []},
        "status": "RUNNING",
        # Política liberada (fail-closed do AgenteNode): sem provedores
        # permitidos o node falha antes de chegar na guarda de orçamento.
        "politica_ia": {
            "provedores_permitidos": ["openai"],
            "categorias_tools_permitidas": ["leitura"],
        },
    }


class TestGuardaOrcamentoAgenteNode:
    """Anti-runaway de custo: bloqueia a próxima chamada LLM no meio do grafo."""

    def test_bloqueia_antes_de_construir_modelo(self):
        runtime = _RuntimeQueExplode()
        node = AgenteNode([], weakref.ref(runtime))
        resultado = node(_estado_guarda(custo=10.0, limite=5.0))
        assert resultado["status"] == "FAILED"
        assert resultado["terminal_motivo"] == "orcamento_da_sessao_excedido"
        assert resultado["messages"][0].tool_calls == []
        assert runtime.chamadas == 0
        tipos = [s["type"] for s in resultado["live_status"]["steps"]]
        assert "limite_orcamento" in tipos

    def test_abaixo_do_limite_segue_para_o_llm(self, monkeypatch):
        from billing_byok.services.roteador import RoteadorLLM

        # Isola a resolução de provedor (unitário, sem DB): o foco é a guarda
        # de orçamento, não o roteador.
        monkeypatch.setattr(RoteadorLLM, "resolver_provedor", lambda self, tid: ("openai", None))
        runtime = _RuntimeOk()
        node = AgenteNode([], weakref.ref(runtime))
        resultado = node(_estado_guarda(custo=1.0, limite=5.0))
        assert runtime.chamadas == 1
        assert resultado["status"] == "RUNNING"
        assert "terminal_motivo" not in resultado

    def test_sem_limite_configurado_nao_bloqueia(self, monkeypatch):
        from billing_byok.services.roteador import RoteadorLLM

        monkeypatch.setattr(RoteadorLLM, "resolver_provedor", lambda self, tid: ("openai", None))
        runtime = _RuntimeOk()
        node = AgenteNode([], weakref.ref(runtime))
        estado = _estado_guarda(custo=999.0, limite=5.0)
        estado["budget_limit"] = None
        resultado = node(estado)
        assert runtime.chamadas == 1
        assert resultado["status"] == "RUNNING"
