# TRACE: 008-alta-coesao-baixo-acoplamento | Auditoria e observabilidade da recuperação RAG (T025). | sha256:f7a94686
"""Auditoria e observabilidade da recuperação RAG (T025).

Cada recuperação gera um ``EventoRecuperacao`` com identidade de
tenant/agente/sessão, decisão de política, modelo/fingerprint, fontes e IDs
resultantes, latência e status — sem conteúdo sensível nem segredos
(a consulta é truncada e redigida, chaves nunca entram no evento).
"""

from __future__ import annotations

from rag.services.auditoria_rag import (
    EventoRecuperacao,
    redigir_consulta,
    registrar_recuperacao,
)
from rag.services.escopo_epochdb import FonteRecuperacao
from rag.services.recuperador_epochdb import RecuperadorRagEpochDB


class MemoriaFalsa:
    def __init__(self, id, text, fonte, namespace="sessao:a:b"):
        self.id = id
        self.text = text
        self.metadata = {"fonte": fonte}
        self.triples = []
        self._fonte = fonte
        self._namespace = namespace


def _recuperador_com_hook(eventos):
    fonte = FonteRecuperacao("sessao", "sessao:a:b", {"tenant_id": "t1"})

    class RepositorioFalso:
        def buscar(self, consulta, *, limite, filtros):
            return [MemoriaFalsa("m1", "texto", "sessao")]

    return RecuperadorRagEpochDB(
        fabrica_repositorio=lambda tenant_id, namespace: RepositorioFalso(),
        resolver_fontes=lambda **kwargs: [fonte],
        ao_recuperar=eventos.append,
    )


def test_redigir_consulta_trunca_e_remove_segredos():
    longa = "x" * 500
    assert len(redigir_consulta(longa)) <= 120
    com_chave = "busque sk-abcdef1234567890 no Bearer token12345678901234567890"
    redigida = redigir_consulta(com_chave)
    assert "sk-abcdef" not in redigida
    assert "token12345" not in redigida
    assert "[REDIGIDO]" in redigida


def test_registrar_recuperacao_com_identidade_e_sem_conteudo():
    evento = registrar_recuperacao(
        tenant_id="t1",
        agente_id="a1",
        sessao_id="s1",
        consulta="qual o procedimento? sk-secreta1234567890",
        decisao_politica="local_sem_envio",
        modelo="intfloat/multilingual-e5-large",
        fingerprint="intfloat/multilingual-e5-large@1024",
        fontes=("sessao",),
        ids_resultado=("m1",),
        latencia_ms=12.5,
        status="ok",
    )
    assert isinstance(evento, EventoRecuperacao)
    assert evento.tenant_id == "t1"
    assert evento.agente_id == "a1"
    assert evento.sessao_id == "s1"
    assert evento.modelo == "intfloat/multilingual-e5-large"
    assert evento.fingerprint == "intfloat/multilingual-e5-large@1024"
    assert evento.fontes == ("sessao",)
    assert evento.ids_resultado == ("m1",)
    assert evento.status == "ok"
    assert "sk-secreta" not in evento.consulta_redigida
    assert "procedimento" in evento.consulta_redigida


def test_recuperador_emite_evento_de_auditoria_por_busca():
    eventos: list = []
    recuperador = _recuperador_com_hook(eventos)
    recuperador.buscar(
        tenant_id="t1",
        agente_id="a1",
        sessao_id="s1",
        departamento_id=None,
        consulta="qual o procedimento?",
        camadas=[],
        limite=5,
    )
    assert len(eventos) == 1
    evento = eventos[0]
    assert evento.tenant_id == "t1"
    assert evento.agente_id == "a1"
    assert evento.sessao_id == "s1"
    assert evento.status == "ok"
    assert evento.ids_resultado == ("m1",)
    assert evento.latencia_ms >= 0.0


def test_falha_no_hook_nao_quebra_a_recuperacao():
    def _hook_quebrado(evento):
        raise RuntimeError("emissor fora do ar")

    fonte = FonteRecuperacao("sessao", "sessao:a:b", {"tenant_id": "t1"})

    class RepositorioFalso:
        def buscar(self, consulta, *, limite, filtros):
            return [MemoriaFalsa("m1", "texto", "sessao")]

    recuperador = RecuperadorRagEpochDB(
        fabrica_repositorio=lambda tenant_id, namespace: RepositorioFalso(),
        resolver_fontes=lambda **kwargs: [fonte],
        ao_recuperar=_hook_quebrado,
    )
    resultados = recuperador.buscar(
        tenant_id="t1",
        agente_id="a1",
        sessao_id="s1",
        departamento_id=None,
        consulta="q",
        camadas=[],
        limite=5,
    )
    assert [r.id for r in resultados] == ["m1"]


def test_recuperador_sem_hook_mantem_comportamento():
    fonte = FonteRecuperacao("sessao", "sessao:a:b", {"tenant_id": "t1"})

    class RepositorioFalso:
        def buscar(self, consulta, *, limite, filtros):
            return []

    recuperador = RecuperadorRagEpochDB(
        fabrica_repositorio=lambda tenant_id, namespace: RepositorioFalso(),
        resolver_fontes=lambda **kwargs: [fonte],
    )
    assert (
        recuperador.buscar(
            tenant_id="t1",
            agente_id="a1",
            sessao_id="s1",
            departamento_id=None,
            consulta="q",
            camadas=[],
            limite=5,
        )
        == []
    )
