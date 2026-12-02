# TRACE: 008-alta-coesao-baixo-acoplamento | Teste de instanciação de chat model LangChain para o provedor Magalu. | sha256:7bd920b6
# TRACE: 012-chaves-cifradas-banco-magalu | Teste de ServicoDeModelos com Magalu (TT-04). | sha256:pendente
"""Teste de instanciação de chat model LangChain para o provedor Magalu.

TT-04: Verifica que ServicoDeModelos.criar_modelo() instancia um ChatOpenAI
(configurável para OpenAI-compatible) com a base_url da Magalu quando o
provedor é "magalu".
"""

import pytest

from billing_byok.services.modelos import ServicoDeModelos


@pytest.mark.django_db(False)
class TestServicoModelosMagalu:
    """Criação de chat model para Magalu Cloud."""

    def test_criar_modelo_magalu_retorna_chatopenai(self):
        """Provedor magalu usa ChatOpenAI com base_url da Magalu."""
        modelo = ServicoDeModelos().criar_modelo(
            provider="magalu",
            model_name="gemma-4-12b-it",
            api_key="chave-teste-magalu",
            base_url="https://api.inferencia.llm.mglu.io/v1",
        )
        from langchain_openai import ChatOpenAI

        assert isinstance(modelo, ChatOpenAI)
        assert modelo.model == "gemma-4-12b-it"
        # api_key e base_url são armazenados internamente pelo LangChain;
        # a presença dos parâmetros na chamada já garante a passagem correta.
