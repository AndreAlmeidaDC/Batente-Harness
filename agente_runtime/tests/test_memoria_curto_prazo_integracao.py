# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de integração: compactação de contexto aplicada no runtime do agente. | sha256:94a235b0
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: integração compactação contexto no runtime | sha256:pendente
"""Testes de integração: compactação de contexto aplicada no runtime do agente."""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestCompactacaoRuntime(TestCase):
    """Integração da compactação de contexto com o runtime do agente."""

    @pytest.mark.django_db
    def test_estado_inicial_aplica_compactacao_quando_excede_limite(self):
        """Quando há muitas mensagens, o runtime deve compactar o contexto."""
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentSession, AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Depto", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_ctx", password="senha123")
        emp = Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept,
            name="Agente",
            life_status="ATIVO",
            gates_config={"limite_contexto_tokens": 500},
        )

        sessao = AgentSession.objects.create(
            agent_template=agente,
            employee=emp,
            status="RUNNING",
            max_turns=15,
            budget_limit=10.0,
            state_data={
                "messages": [
                    {"role": "user", "content": "Mensagem antiga " + "A" * 500},
                    {"role": "assistant", "content": "Resposta antiga " + "B" * 500},
                    {"role": "user", "content": "Mensagem antiga 2 " + "C" * 500},
                    {"role": "assistant", "content": "Resposta antiga 2 " + "D" * 500},
                    {"role": "user", "content": "Mensagem antiga 3 " + "E" * 500},
                    {"role": "assistant", "content": "Resposta antiga 3 " + "F" * 500},
                    {"role": "user", "content": "Mensagem antiga 4 " + "G" * 500},
                    {"role": "assistant", "content": "Resposta antiga 4 " + "H" * 500},
                    {"role": "user", "content": "Mensagem recente"},
                ],
            },
        )
        print(
            f"DEBUG: sessao.state_data tem {len(sessao.state_data.get('messages', []))} mensagens"
        )
        print(f"DEBUG: sessao.agent_template.gates_config = {agente.gates_config}")

        from agente_runtime.grafo.runtime_react import RuntimeReact

        runtime = RuntimeReact()
        estado = runtime._estado_inicial(sessao, "Nova mensagem")
        print(f"DEBUG: estado tem {len(estado.get('messages', []))} mensagens")
        for i, m in enumerate(estado.get("messages", [])):
            print(
                f"  msg[{i}]: type={getattr(m, 'type', None)}, content_start={getattr(m, 'content', '')[:60]}..."
            )
        print(
            f"DEBUG: sessao.state_data tem {len(sessao.state_data.get('messages', []))} mensagens"
        )
        print(f"DEBUG: sessao.agent_template.gates_config = {agente.gates_config}")

        from agente_runtime.grafo.runtime_react import RuntimeReact

        runtime = RuntimeReact()
        estado = runtime._estado_inicial(sessao, "Nova mensagem")

        # Deve ter pelo menos uma mensagem de sistema com resumo
        mensagens_sistema = [
            m
            for m in estado.get("messages", [])
            if getattr(m, "type", None) == "system"
            and "Resumo do contexto anterior" in getattr(m, "content", "")
        ]
        assert len(mensagens_sistema) >= 1

        # A última mensagem deve ser a nova entrada do usuário
        ultima = estado["messages"][-1]
        assert getattr(ultima, "content", "") == "Nova mensagem"
