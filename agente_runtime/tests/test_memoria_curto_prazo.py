# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para gestão de contexto de curto prazo com compactação automática. | sha256:d102bd03
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: memória de curto prazo com compactação | sha256:pendente
"""Testes TDD para gestão de contexto de curto prazo com compactação automática.

Cobre:
- Detecção de estouro de janela de contexto por contagem de tokens
- Resumo de mensagens antigas preservando as últimas N
- Injeção do resumo como system message adicional
- Não perder informações críticas (últimas mensagens intactas)
- Isolamento por sessão (cada sessão tem seu próprio resumo)
"""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestMemoriaCurtoPrazo(TestCase):
    """Gestão de memória de curto prazo com compactação."""

    @pytest.mark.django_db
    def test_contagem_tokens_estoura_limite(self):
        """Quando o contexto excede o limite, deve disparar compactação."""
        from agente_runtime.services.memoria_sessao import estourou_limite_contexto

        mensagens = [
            {"role": "user", "content": "A" * 2000},
            {"role": "assistant", "content": "B" * 2000},
            {"role": "user", "content": "C" * 2000},
            {"role": "assistant", "content": "D" * 2000},
        ]

        resultado = estourou_limite_contexto(mensagens, limite_tokens=1500)
        assert resultado is True

    @pytest.mark.django_db
    def test_contagem_tokens_dentro_limite(self):
        """Quando o contexto está dentro do limite, não compacta."""
        from agente_runtime.services.memoria_sessao import estourou_limite_contexto

        mensagens = [
            {"role": "user", "content": "Ola"},
            {"role": "assistant", "content": "Tudo bem?"},
        ]

        resultado = estourou_limite_contexto(mensagens, limite_tokens=10000)
        assert resultado is False

    @pytest.mark.django_db
    def test_compactacao_preserva_ultimas_mensagens(self):
        """Ao compactar, as últimas N mensagens devem permanecer intactas."""
        from agente_runtime.services.memoria_sessao import compactar_contexto

        mensagens = [
            {"role": "user", "content": "Mensagem antiga 1"},
            {"role": "assistant", "content": "Resposta antiga 1"},
            {"role": "user", "content": "Mensagem antiga 2"},
            {"role": "assistant", "content": "Resposta antiga 2"},
            {"role": "user", "content": "Mensagem recente 1"},
            {"role": "assistant", "content": "Resposta recente 1"},
        ]

        resultado = compactar_contexto(mensagens, manter_ultimas=2, limite_tokens=100)

        assert len(resultado) >= 2
        # As últimas 2 devem estar intactas
        assert resultado[-2]["content"] == "Mensagem recente 1"
        assert resultado[-1]["content"] == "Resposta recente 1"

    @pytest.mark.django_db
    def test_compactacao_gera_resumo(self):
        """Mensagens antigas devem ser resumidas em uma única mensagem de sistema."""
        from agente_runtime.services.memoria_sessao import compactar_contexto

        mensagens = [
            {"role": "user", "content": "Preciso analisar as vendas de janeiro"},
            {
                "role": "assistant",
                "content": "Analisei as vendas de janeiro: faturamento de R$ 50.000",
            },
            {"role": "user", "content": "Mensagem recente"},
        ]

        resultado = compactar_contexto(mensagens, manter_ultimas=1, limite_tokens=50)

        # Deve ter uma mensagem de resumo + a última
        resumos = [
            m
            for m in resultado
            if m.get("role") == "system" and "resumo" in m.get("content", "").lower()
        ]
        assert len(resumos) >= 1
        assert resultado[-1]["content"] == "Mensagem recente"

    @pytest.mark.django_db
    def test_isolamento_por_sessao(self):
        """Cada sessão deve ter seu próprio resumo de memória."""
        from agente_runtime.services.memoria_sessao import MemoriaSessao

        memoria_a = MemoriaSessao(sessao_id="sessao-a")
        memoria_b = MemoriaSessao(sessao_id="sessao-b")

        memoria_a.adicionar_resumo("Resumo da sessao A")
        memoria_b.adicionar_resumo("Resumo da sessao B")

        assert memoria_a.obter_resumo() == "Resumo da sessao A"
        assert memoria_b.obter_resumo() == "Resumo da sessao B"
        assert memoria_a.obter_resumo() != memoria_b.obter_resumo()
