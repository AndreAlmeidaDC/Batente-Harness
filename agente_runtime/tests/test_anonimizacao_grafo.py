# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para anonimização no grafo React. | sha256:9bb0622e
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: anonimização no grafo | sha256:pendente
"""Testes TDD para anonimização no grafo React.

Cobre:
- Anonimização de mensagens antes de enviar para LLM
- Desanonimização para exibição ao usuário
- Isolamento por tenant
- Não anonimiza se não há provedor externo
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestAnonimizacaoNoGrafo(TestCase):
    """Testes de anonimização no grafo do agente."""

    @pytest.mark.django_db
    def test_anonimiza_pii_antes_de_llm(self):
        """Mensagens com PII devem ser anonimizadas antes de enviar para LLM."""
        from agente_runtime.grafo.nodes.anonimizacao_node import AnonimizacaoNode

        estado = {
            "session_id": "sessao-123",
            "tenant_id": "tenant-123",
            "politica_ia": {"rede_externa_permitida": True},
            "messages": [
                {"role": "user", "content": "Meu CPF é 111.444.777-35 e email joao@empresa.com"}
            ],
        }

        node = AnonimizacaoNode()
        resultado = node(estado)

        mensagens = resultado.get("messages", [])
        assert len(mensagens) == 1
        conteudo = mensagens[0].content if hasattr(mensagens[0], "content") else str(mensagens[0])
        assert "111.444.777-35" not in conteudo
        assert "joao@empresa.com" not in conteudo
        assert "[CPF" in conteudo
        assert "[EMAIL" in conteudo

    @pytest.mark.django_db
    def test_nao_anonimiza_se_sem_provedor_externo(self):
        """Sem provedor externo, não anonimiza."""
        from agente_runtime.grafo.nodes.anonimizacao_node import AnonimizacaoNode

        estado = {
            "session_id": "sessao-123",
            "tenant_id": "tenant-123",
            "politica_ia": {"rede_externa_permitida": False},
            "messages": [{"role": "user", "content": "CPF: 111.444.777-35"}],
        }

        node = AnonimizacaoNode()
        resultado = node(estado)

        # Sem provedor externo, não deve anonimizar: retorna {} ou mensagens inalteradas
        assert resultado == {} or resultado.get("messages") == estado["messages"]

    @pytest.mark.django_db
    def test_desanonimiza_para_exibicao(self):
        """Desanonimiza texto para exibição ao usuário."""
        from langchain_core.messages import HumanMessage

        from agente_runtime.grafo.nodes.anonimizacao_node import DesanonimizacaoNode
        from agente_runtime.services.anonimizacao import mascarar_pii

        sessao_id = "sessao-teste"
        tenant_id = "tenant-teste"
        texto_original = "CPF: 111.444.777-35"

        mascarado, mapa = mascarar_pii(texto_original, sessao_id, tenant_id)

        estado = {
            "session_id": sessao_id,
            "tenant_id": tenant_id,
            "mapa_anonimizacao": mapa,
            "messages": [HumanMessage(content=mascarado)],
        }

        node = DesanonimizacaoNode()
        resultado = node(estado)

        mensagens = resultado.get("messages", [])
        conteudo = mensagens[0].content if hasattr(mensagens[0], "content") else str(mensagens[0])
        assert "111.444.777-35" in conteudo
