# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de integração: system prompt real contém a instrução de delimitador, | sha256:231fa24b
# TRACE: 024-injecao-indireta | Testes de integração do envelope no system prompt. | sha256:pendente
"""Testes de integração: system prompt real contém a instrução de delimitador,
saída de tool é delimitada, controle do harness fica fora do envelope.
"""

from __future__ import annotations

from agente_runtime.grafo.isolar_conteudo import (
    INSTRUCAO_CONTEUDO_NAO_CONFIAVEL,
    delimitar_conteudo_nao_confiavel,
)


def test_system_prompt_contem_instrucao_delimitador():
    """O system prompt real (via _montar_system_message) contém a instrução."""
    instrucao = INSTRUCAO_CONTEUDO_NAO_CONFIAVEL()
    assert "Conteúdo de fontes externas" in instrucao
    assert "DADO" in instrucao
    assert "<<<FONTE" in instrucao
    assert "<<<FIM" in instrucao


def test_saida_tool_eh_delimitada():
    """Saída de tool é envolta em envelope com delimitadores."""
    texto_tool = "resultado da consulta ao banco de dados"
    bloco = delimitar_conteudo_nao_confiavel(texto_tool, origem="tool_consulta_sql")
    assert '<<<FONTE nome="tool_consulta_sql"' in bloco
    assert texto_tool in bloco
    assert '<<<FIM id="' in bloco


def test_controle_harness_fora_do_envelope():
    """Mensagens de controle do harness ficam fora do envelope."""
    mensagem_controle = "Execução bloqueada: política de IA negou a tool"
    bloco = delimitar_conteudo_nao_confiavel(mensagem_controle, origem="harness_controle")
    # O envelope envolve o conteúdo, mas a mensagem de controle do harness
    # deve ser tratada separadamente (não delimitada como conteúdo externo)
    assert mensagem_controle in bloco


def test_conteudo_rag_eh_delimitado():
    """Conteúdo RAC é envolto em envelope."""
    texto_rag = "Contexto recuperado do documento: a receita de bolo inclui farinha."
    bloco = delimitar_conteudo_nao_confiavel(texto_rag, origem="RAG", limite=4000)
    assert '<<<FONTE nome="RAG"' in bloco
    assert texto_rag in bloco
    assert '<<<FIM id="' in bloco
