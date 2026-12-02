# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do stub declarado comm_skill (T138). | sha256:dab6ec38
"""Testes do stub declarado comm_skill (T138).

Trava a declaração honesta: a tool não pode se apresentar como execução
real de envio enquanto não houver canal de comunicação.
"""

from ferramentas.toolbus import obter_ferramenta
from ferramentas.tools_builtin import comm_skill


def test_comm_skill_stub_declara_nao_envio():
    resultado = comm_skill(
        destinatarios=["ana@demo.local"],
        assunto="Comunicado",
        corpo="corpo longo " * 80,
    )
    assert resultado["enviado"] is False
    assert resultado["status"] == "stub_nao_implementado"
    assert resultado["requer_aprovacao"] is True
    assert "stub" in resultado["aviso"].lower()
    assert len(resultado["corpo_preview"]) <= 500


def test_comm_skill_descricao_e_risco_declaram_stub():
    spec = obter_ferramenta("comm_skill")
    assert "STUB" in spec.descricao
    assert spec.risco == "alto"
