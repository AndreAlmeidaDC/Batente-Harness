# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do anonimizador LLM e Log. | sha256:27fd50b7
"""Testes do anonimizador LLM e Log."""

import pytest

from anonimizacao.services.anonimizador import AnonimizadorLLM, AnonimizadorLog

TENANT_ID = "tenant-teste-123"


@pytest.mark.django_db
def test_sanitiza_texto_simples():
    a = AnonimizadorLLM()
    resultado = a.sanitizar_para_llm("Meu CPF é 123.456.789-09", TENANT_ID, "llm_prompt")
    assert "123.456.789-09" not in resultado.texto_sanitizado
    import re

    assert re.search(r"\*{3}\.\*{3}\.\*{3}-", resultado.texto_sanitizado)


@pytest.mark.django_db
def test_sanitiza_multiplos_tipos():
    a = AnonimizadorLLM()
    resultado = a.sanitizar_para_llm(
        "CPF 123.456.789-09 e email joao@empresa.com", TENANT_ID, "llm_prompt"
    )
    assert "123.456.789-09" not in resultado.texto_sanitizado
    assert "joao@empresa.com" not in resultado.texto_sanitizado
    import re

    assert re.search(r"\*{3}\.\*{3}\.\*{3}-", resultado.texto_sanitizado)


@pytest.mark.django_db
def test_sanitiza_mensagens_llm():
    a = AnonimizadorLLM()
    mensagens = [
        {"role": "system", "content": "Você é um assistente"},
        {"role": "user", "content": "Meu CPF é 123.456.789-09"},
    ]
    sanitizadas = a.sanitizar_mensagens(mensagens, TENANT_ID, "llm_prompt")
    assert "123.456.789-09" not in sanitizadas[1]["content"]
    assert sanitizadas[0]["content"] == "Você é um assistente"


@pytest.mark.django_db
def test_revelar_no_output():
    """Verifica que máscaras na resposta do LLM são revertidas para valores originais."""
    a = AnonimizadorLLM()

    # Primeiro sanitiza um texto para criar o mapeamento
    resultado = a.sanitizar_para_llm("Meu CPF é 123.456.789-09", TENANT_ID, "llm_prompt")
    texto_sanitizado = resultado.texto_sanitizado

    # Simula resposta do LLM contendo a máscara
    resposta_llm = f"O CPF do cliente é {texto_sanitizado.split('é ')[-1]}"

    # Revela máscaras
    revelado = a.revelar_no_output(resposta_llm, TENANT_ID)
    assert "123.456.789-09" in revelado


@pytest.mark.django_db
def test_sanitiza_detalhe_log():
    a = AnonimizadorLog()
    detalhe = {
        "employee_id": "uuid-123",
        "prompt": "CPF do cliente: 123.456.789-09",
        "metadata": {"cpf": "123.456.789-09"},
    }
    resultado = a.sanitizar_detalhe(detalhe, TENANT_ID, "log_rastreio")
    assert "123.456.789-09" not in str(resultado)
    import re

    assert re.search(r"\*{3}\.\*{3}\.\*{3}-", resultado["prompt"])


@pytest.mark.django_db
def test_relatorio_eventos():
    """Verifica que eventos de anonimização são gravados para relatório."""
    from anonimizacao.services.anonimizador import AnonimizadorLLM

    a = AnonimizadorLLM()
    a.sanitizar_para_llm("CPF 123.456.789-09", TENANT_ID, "llm_prompt")

    relatorio = AnonimizadorLLM.gerar_relatorio_eventos(TENANT_ID)
    assert len(relatorio) >= 1
    assert relatorio[0]["tipo_dado"] == "cpf"
    assert relatorio[0]["contexto"] == "llm_prompt"
    assert relatorio[0]["valor_original_hash"]  # hash não vazio
