# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do opt-in e da saúde do RAG (T140). | sha256:c396213b
"""Testes do opt-in e da saúde do RAG (T140).

Trava que o chat informa RAG desligado ou indisponível no trace da
sessão, e que sem habilitar globalmente o RAG nunca é consultado.
"""

from types import SimpleNamespace
from uuid import uuid4

from django.test import override_settings

from agente_runtime.grafo.react_loop_helpers import _recuperar_rag_se_aplicavel


def _sessao(rag_camadas=None):
    """Monta sessão falsa leve com o template na configuração pedida."""
    template = SimpleNamespace(rag_camadas=rag_camadas)
    return SimpleNamespace(id=uuid4(), agent_template=template)


def test_agente_sem_rag_camadas_retorna_none():
    ctx, info = _recuperar_rag_se_aplicavel(_sessao(None), "oi")
    assert ctx == ""
    assert info is None


def test_rag_desligado_informa_estado(monkeypatch):
    def _nao_deve_ser_chamado(*args, **kwargs):
        raise AssertionError("RAG não deve ser consultado quando desligado")

    monkeypatch.setattr("rag.servico.recuperar_contexto_agente", _nao_deve_ser_chamado)
    with override_settings(RAG_HABILITADO=False):
        ctx, info = _recuperar_rag_se_aplicavel(_sessao(["empresa"]), "oi")
    assert ctx == ""
    assert info["estado"] == "desligado"
    assert info["chars"] == 0
    assert info["duration_ms"] == 0


def test_rag_habilitado_retorna_contexto_ok(monkeypatch):
    monkeypatch.setattr(
        "rag.servico.recuperar_contexto_agente",
        lambda *args, **kwargs: {"contexto": "regra fiscal X"},
    )
    with override_settings(RAG_HABILITADO=True):
        ctx, info = _recuperar_rag_se_aplicavel(_sessao(["empresa"]), "oi")
    assert ctx.startswith("## Base de Conhecimento")
    assert "regra fiscal X" in ctx
    assert info["estado"] == "ok"
    assert info["chars"] > 0
    assert info["duration_ms"] >= 0


def test_rag_indisponivel_informa_erro(monkeypatch):
    def _quebra(*args, **kwargs):
        raise RuntimeError("epochdb down")

    monkeypatch.setattr("rag.servico.recuperar_contexto_agente", _quebra)
    with override_settings(RAG_HABILITADO=True):
        ctx, info = _recuperar_rag_se_aplicavel(_sessao(["empresa"]), "oi")
    assert ctx == ""
    assert info["estado"] == "indisponivel"
    assert "epochdb down" in info["erro"]
    assert info["chars"] == 0
