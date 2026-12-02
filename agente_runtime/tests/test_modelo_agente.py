# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do modelo configurado no 'AgentTemplate' (T145). | sha256:cad6c980
"""Testes do modelo configurado no `AgentTemplate` (T145).

Cobre a prioridade do agente sobre o padrão do tenant, o fallback quando
não há `model_config`, a defesa cross-tenant e a passagem de
`agent_template_id` no estado/call do AgenteNode. Nenhum teste roda nesta
etapa — validação conjunta ao final.
"""

from __future__ import annotations

import weakref

import pytest

from agente_runtime.grafo.modelo import construir_chat_model
from agente_runtime.grafo.nodes.agente_node import AgenteNode
from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig, TenantModelConfig
from billing_byok.services.roteador import RoteamentoError
from multi_tenant.models import Department, Tenant

VAULT = "agente_runtime.grafo.modelo.obter_adaptador_vault"
POR_PROVEDOR = "agente_runtime.grafo.modelo._por_provedor"
ROTEADOR = "agente_runtime.grafo.modelo.RoteadorLLM"


class _ModeloFake:
    def __init__(self):
        self.tools = None

    def bind_tools(self, tools):
        self.tools = tools
        return self


class _VaultFake:
    def get_secret(self, ref):
        return f"chave:{ref}"


@pytest.fixture
def cenario(db, politica_liberada):
    """Tenant A com config própria + tenant B distinto."""
    tenant_a = Tenant.objects.create(name="PME A")
    tenant_b = Tenant.objects.create(name="PME B")
    politica_liberada(tenant_a)  # runtime fail-closed: sem política, LLM é bloqueado
    politica_liberada(tenant_b)
    depto_a = Department.objects.create(tenant=tenant_a, name="TI")
    depto_b = Department.objects.create(tenant=tenant_b, name="RH")
    return {"tenant_a": tenant_a, "tenant_b": tenant_b, "depto_a": depto_a, "depto_b": depto_b}


def _config(tenant, model_name, ref):
    return TenantModelConfig.objects.create(
        tenant=tenant,
        provider="openai",
        model_name=model_name,
        api_key_vault_ref=ref,
    )


def _byok_config(tenant):
    plano = BillingPlan.objects.create(name="Plano", price_monthly=0)
    return TenantByokConfig.objects.create(
        tenant=tenant,
        plan=plano,
        byok_enabled=True,
        byok_provider="openai",
        byok_api_key_vault_ref="vault/plataforma",
    )


class TestModeloDoAgente:
    """Prioridade: `AgentTemplate.model_config` > modelo padrão do tenant."""

    def test_agente_com_model_config_usa_o_modelo_do_agente(self, cenario, monkeypatch):
        config = _config(cenario["tenant_a"], "modelo-da-pme-a", "vault/pme-a")
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente A",
            model_config=config,
            life_status="ATIVO",
        )
        capturas: list[tuple] = []
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        monkeypatch.setattr(
            POR_PROVEDOR,
            lambda provider, cfg, api_key: (
                capturas.append((provider, cfg, api_key)) or _ModeloFake()
            ),
        )

        modelo = construir_chat_model(
            str(cenario["tenant_a"].id),
            tools=["tool_x"],
            agent_template_id=str(template.id),
        )

        assert capturas == [("openai", config, "chave:vault/pme-a")]
        assert modelo.tools == ["tool_x"]

    def test_agente_sem_model_config_cai_no_padrao_do_tenant(self, cenario, monkeypatch):
        byok = _byok_config(cenario["tenant_a"])
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"], name="Agente sem modelo", life_status="ATIVO"
        )
        capturas: list[tuple] = []
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        monkeypatch.setattr(
            POR_PROVEDOR,
            lambda provider, cfg, api_key: (
                capturas.append((provider, cfg, api_key)) or _ModeloFake()
            ),
        )
        monkeypatch.setattr(
            ROTEADOR,
            type(
                "FakeRoteador",
                (),
                {"resolver_provedor": lambda self, tenant_id: ("openai", byok)},
            ),
        )

        construir_chat_model(str(cenario["tenant_a"].id), agent_template_id=str(template.id))

        assert capturas == [("openai", byok, "chave:vault/plataforma")]

    def test_template_de_outro_tenant_e_ignorado(self, cenario, monkeypatch):
        """Chamada do tenant A nunca resolve o modelo do template da PME B."""
        config_b = _config(cenario["tenant_b"], "modelo-da-pme-b", "vault/pme-b")
        template_b = AgentTemplate.objects.create(
            department=cenario["depto_b"],
            name="Agente B",
            model_config=config_b,
            life_status="ATIVO",
        )
        byok = _byok_config(cenario["tenant_a"])
        capturas: list[tuple] = []
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        monkeypatch.setattr(
            POR_PROVEDOR,
            lambda provider, cfg, api_key: capturas.append((provider, cfg)) or _ModeloFake(),
        )
        monkeypatch.setattr(
            ROTEADOR,
            type(
                "FakeRoteador",
                (),
                {"resolver_provedor": lambda self, tenant_id: ("openai", byok)},
            ),
        )

        construir_chat_model(str(cenario["tenant_a"].id), agent_template_id=str(template_b.id))

        assert capturas == [("openai", byok)]

    def test_model_config_de_outro_tenant_e_ignorado(self, cenario, monkeypatch):
        """Defesa: template do tenant A apontando config do tenant B cai no padrão."""
        config_b = _config(cenario["tenant_b"], "modelo-alheio", "vault/alheio")
        template_a = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente A apontado",
            model_config=config_b,
            life_status="ATIVO",
        )
        byok = _byok_config(cenario["tenant_a"])
        capturas: list[tuple] = []
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        monkeypatch.setattr(
            POR_PROVEDOR,
            lambda provider, cfg, api_key: capturas.append((provider, cfg)) or _ModeloFake(),
        )
        monkeypatch.setattr(
            ROTEADOR,
            type(
                "FakeRoteador",
                (),
                {"resolver_provedor": lambda self, tenant_id: ("openai", byok)},
            ),
        )

        construir_chat_model(str(cenario["tenant_a"].id), agent_template_id=str(template_a.id))

        assert capturas == [("openai", byok)]

    def test_chave_ausente_no_config_do_agente_levanta_roteamento(self, cenario, monkeypatch):
        config = _config(cenario["tenant_a"], "modelo-sem-chave", "")
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente B",
            model_config=config,
            life_status="ATIVO",
        )
        monkeypatch.setattr(VAULT, lambda: _VaultFake())

        with pytest.raises(RoteamentoError):
            construir_chat_model(str(cenario["tenant_a"].id), agent_template_id=str(template.id))

    def test_modelo_do_agente_com_chave_cifrada_sem_vault(self, cenario, monkeypatch):
        """Chave cifrada no banco basta quando não há Vault (VAULT_MODE vazio)."""
        from billing_byok.services.criptografia import cifrar

        config = TenantModelConfig.objects.create(
            tenant=cenario["tenant_a"],
            provider="openai",
            model_name="modelo-cifrado",
            api_key_vault_ref="",
            api_key_cifrada=cifrar("sk-teste-cifrada"),
        )
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente cifrado",
            model_config=config,
            life_status="ATIVO",
        )
        capturas: list[tuple] = []
        monkeypatch.setattr(VAULT, lambda: None)
        monkeypatch.setattr(
            POR_PROVEDOR,
            lambda provider, cfg, api_key: (
                capturas.append((provider, cfg, api_key)) or _ModeloFake()
            ),
        )

        construir_chat_model(str(cenario["tenant_a"].id), agent_template_id=str(template.id))

        assert capturas == [("openai", config, "sk-teste-cifrada")]


class TestEstadoEAgenteNode:
    """`agent_template_id` chega ao estado e ao call do model_builder."""

    def test_estado_inicial_expoe_agent_template_id(self, cenario, db):
        from agente_runtime.grafo.runtime_react import RuntimeReact

        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente Estado",
            persona_prompt="voce e um agente",
            life_status="ATIVO",
        )
        sessao = AgentSession.objects.create(agent_template=template, max_turns=3)
        runtime = RuntimeReact()

        estado = runtime._estado_inicial(sessao, "ola")

        assert estado["agent_template_id"] == str(template.id)
        assert estado["tenant_id"] == str(cenario["tenant_a"].id)

    def test_agente_node_passa_agent_template_id_ao_builder(self, cenario, db):
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"], name="Agente Node", life_status="ATIVO"
        )
        stub = _RuntimeQueFalha()
        node = AgenteNode(tools=[], runtime_ref=weakref.ref(stub))

        resultado = node(
            {
                "session_id": "sessao-teste-1234",
                "tenant_id": str(cenario["tenant_a"].id),
                "agent_template_id": str(template.id),
                "current_turn": 1,
                "messages": [],
                "live_status": {"phase": "idle", "steps": []},
                # Política liberada (fail-closed do AgenteNode).
                "politica_ia": {
                    "provedores_permitidos": ["openai"],
                    "categorias_tools_permitidas": ["leitura"],
                },
            }
        )

        assert resultado["status"] == "FAILED"
        assert stub.capturas == [
            {
                "tenant_id": str(cenario["tenant_a"].id),
                "agent_template_id": str(template.id),
            }
        ]


class TestHiperparametrosDoTemplate:
    """Cada agente chama o LLM com a sua própria amostragem."""

    def test_template_devolve_hiperparametros_limitados_as_faixas(self, cenario):
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente Hiper",
            life_status="ATIVO",
            temperature=9.0,
            top_p=5.0,
            top_k=40,
            max_tokens=0,
            frequency_penalty=3.0,
            presence_penalty=-3.0,
        )

        hiper = template.hiperparametros

        assert hiper["temperature"] == 2.0
        assert hiper["top_p"] == 1.0
        assert hiper["top_k"] == 40
        assert hiper["max_tokens"] == 4096
        assert hiper["frequency_penalty"] == 2.0
        assert hiper["presence_penalty"] == -2.0

    def test_leitura_do_template_respeita_tenant(self, cenario):
        from agente_runtime.grafo.modelo import hiperparametros_do_template

        template_b = AgentTemplate.objects.create(
            department=cenario["depto_b"], name="Agente B", life_status="ATIVO"
        )

        assert hiperparametros_do_template(None, str(cenario["tenant_a"].id)) is None
        assert hiperparametros_do_template(str(template_b.id), str(cenario["tenant_a"].id)) is None
        assert hiperparametros_do_template(str(template_b.id), str(cenario["tenant_b"].id))

    def test_construir_chat_model_aplica_a_amostragem_do_agente(self, cenario, monkeypatch):
        from langchain_openai import ChatOpenAI

        config = _config(cenario["tenant_a"], "gpt-4o", "vault/pme-a")
        template = AgentTemplate.objects.create(
            department=cenario["depto_a"],
            name="Agente Preciso",
            model_config=config,
            life_status="ATIVO",
            temperature=0.15,
            top_p=0.6,
            top_k=40,
            max_tokens=2048,
        )
        _byok_config(cenario["tenant_a"])
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        modelo = ChatOpenAI(model="gpt-4o", api_key="teste", temperature=0.7)
        monkeypatch.setattr(POR_PROVEDOR, lambda provider, cfg, api_key: modelo)
        monkeypatch.setattr(
            ROTEADOR,
            type(
                "FakeRoteador",
                (),
                {"resolver_provedor": lambda self, tenant_id: ("openai", config)},
            ),
        )

        resultado = construir_chat_model(
            str(cenario["tenant_a"].id), agent_template_id=str(template.id)
        )

        assert resultado.temperature == 0.15
        assert resultado.top_p == 0.6
        # top_k não existe no ChatOpenAI: descartado sem derrubar a chamada.
        assert not hasattr(resultado, "top_k") or getattr(resultado, "top_k", None) is None

    def test_sem_template_o_modelo_fica_com_padrao(self, cenario, monkeypatch):
        from langchain_openai import ChatOpenAI

        _byok_config(cenario["tenant_a"])
        monkeypatch.setattr(VAULT, lambda: _VaultFake())
        monkeypatch.setattr(
            "agente_runtime.grafo.modelo._obter_chave_da_config",
            lambda provider, vault_ref, config=None: "chave-teste",
        )
        modelo = ChatOpenAI(model="gpt-4o", api_key="teste", temperature=0.7)
        monkeypatch.setattr(POR_PROVEDOR, lambda provider, cfg, api_key: modelo)
        monkeypatch.setattr(
            ROTEADOR,
            type(
                "FakeRoteador",
                (),
                {"resolver_provedor": lambda self, tenant_id: ("openai", None)},
            ),
        )

        resultado = construir_chat_model(str(cenario["tenant_a"].id))

        assert resultado.temperature == 0.7


class _RuntimeQueFalha:
    """Builder que registra o call e falha rápido (sem LLM real)."""

    def __init__(self):
        self.capturas: list[dict] = []

    def model_builder(self, tenant_id, *, tools=None, agent_template_id=None):
        self.capturas.append({"tenant_id": tenant_id, "agent_template_id": agent_template_id})
        raise RoteamentoError("sem modelo no teste")
