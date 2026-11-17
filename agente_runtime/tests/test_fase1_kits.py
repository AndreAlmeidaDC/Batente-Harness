# TRACE: 008-alta-coesao-baixo-acoplamento | Testes Fase 1: determinismo, kit espec_loop, allowlist, verificacao em loop. | sha256:0558a10d
"""Testes Fase 1: determinismo, kit espec_loop, allowlist, verificacao em loop.

Feature 003 - Motor de Agentes (Fase 1, T019).
"""

from __future__ import annotations

from agente_runtime.especificacao.spec import AgentSpec, ToolSpec


def test_agent_spec_ferramentas_permitidas():
    """Allowlist de ferramentas retornada pela spec."""
    spec = AgentSpec(
        nome="agente-teste",
        tools=[ToolSpec(nome="ler_arquivo"), ToolSpec(nome="escrever_arquivo")],
    )
    assert "ler_arquivo" in spec.ferramentas_permitidas()
    assert "escrever_arquivo" in spec.ferramentas_permitidas()


def test_agent_spec_exige_aprovacao():
    """Gate de aprovacao detectado pela spec."""
    from agente_runtime.especificacao.spec import GateEspec

    spec_sem_aprovacao = AgentSpec(
        nome="sem-aprovacao",
        gates=[GateEspec(nome="clarificacao", tipo="clarificacao")],
    )
    assert not spec_sem_aprovacao.exige_aprovacao()

    spec_com_aprovacao = AgentSpec(
        nome="com-aprovacao",
        gates=[GateEspec(nome="aprovacao", tipo="aprovacao")],
    )
    assert spec_com_aprovacao.exige_aprovacao()


__all__ = [
    "test_agent_spec_ferramentas_permitidas",
    "test_agent_spec_exige_aprovacao",
]
