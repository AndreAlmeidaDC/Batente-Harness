# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do extrator de grafo separado do embedder (T009, RN-10/RF-12). | sha256:e0024202
# TRACE: 008-alta-coesao-baixo-acoplamento | sha256:00000000
"""Testes do extrator de grafo separado do embedder (T009, RN-10/RF-12).

O extrator e um passo explicito do app, distinto dos embeddings: valida as
triplas brutas do LLM e devolve confianca, origem documento/chunk e versao
do extrator. Extrator local (Ollama) roda sem politica; provedor externo
(Gemini) so envia conteudo com politica corporativa positiva e a decisao
fica auditada — a negativa acontece antes de qualquer chamada de LLM.
"""

from __future__ import annotations

import pytest

from multi_tenant.models import Tenant
from permissoes.models import SecurityEvent
from rag.erros import ProcessamentoExternoNegado
from rag.extrator_grafo import ExtratorGrafo, provedor_externo, validar_triplas
from rag.models import PoliticaProcessamentoExterno

pytestmark = pytest.mark.django_db

SCHEMA = {
    "tipos_entidade": {
        "EMPRESA": {"descricao": "Pessoa juridica"},
        "FORNECEDOR": {"descricao": "Quem fornece insumos"},
    },
    "tipos_relacionamento": {
        "FORNECE": {"descricao": "Relacao de fornecimento"},
        "TRABALHA_EM": {"descricao": "Vinculo de trabalho"},
    },
}


class RoteadorFalso:
    """Duck typing do RoteadorLLM: so resolver_provedor/plan_model."""

    def __init__(self, provedor: str, modelo: str) -> None:
        self.provedor = provedor
        self.modelo = modelo
        self.chamadas = 0

    def resolver_provedor(self, tenant_id):
        self.chamadas += 1
        return self.provedor, object()

    def plan_model(self, provedor, config) -> str:
        return self.modelo


class ExtracaoFalsa:
    """LLM de extracao injetado: registra chamadas em vez de rede."""

    def __init__(self, relacoes: list[dict] | None = None) -> None:
        self.relacoes = relacoes if relacoes is not None else _relacoes()
        self.chamadas = 0

    def __call__(self, *, tenant_id, texto: str, schema: dict | None = None) -> dict:
        self.chamadas += 1
        return {"entidades": [], "relacoes": list(self.relacoes)}


def _relacoes() -> list[dict]:
    return [
        {
            "origem": "Acme Ltda",
            "destino": "Beta SA",
            "tipo": "FORNECE",
            "confianca": 0.9,
        }
    ]


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Extrator")


def _evento(tipo: str) -> SecurityEvent:
    return SecurityEvent.objects.get(event_type=tipo)


# ── Validacao de triplas ─────────────────────────────────────────────


def test_validar_triplas_so_mantem_relacoes_no_schema():
    brutas = [
        {"origem": "Acme Ltda", "destino": "Beta SA", "tipo": "FORNECE"},
        {"origem": "", "destino": "Beta SA", "tipo": "FORNECE"},
        {"origem": "Acme Ltda", "destino": "Acme Ltda", "tipo": "FORNECE"},
        {"origem": "Acme Ltda", "destino": "Beta SA", "tipo": "VENDE_ESPACO"},
        {"origem": "Acme Ltda", "destino": "B", "tipo": "FORNECE"},
        {"origem": "Acme Ltda", "destino": "Beta SA", "tipo": "   "},
    ]

    triplas = validar_triplas(
        brutas,
        schema=SCHEMA,
        documento_id="doc-1",
        chunk_id="c0",
        extrator="llama3.1",
        provedor="ollama",
    )

    assert [t.tupla for t in triplas] == [("Acme Ltda", "FORNECE", "Beta SA")]


def test_validar_triplas_carrega_proveniencia_confianca_e_versao():
    triplas = validar_triplas(
        _relacoes(),
        schema=SCHEMA,
        documento_id="doc-9",
        chunk_id="chunk-3",
        extrator="gemini-2.5-flash",
        provedor="google",
    )

    tripla = triplas[0]
    assert tripla.documento_id == "doc-9"
    assert tripla.chunk_id == "chunk-3"
    assert tripla.extrator == "gemini-2.5-flash"
    assert tripla.provedor == "google"
    assert tripla.confianca == pytest.approx(0.9)
    assert tripla.metadados == {
        "documento_id": "doc-9",
        "chunk_id": "chunk-3",
        "confianca": pytest.approx(0.9),
        "extrator": "gemini-2.5-flash",
        "provedor": "google",
    }


def test_validar_triplas_confianca_padrao_faixa_e_texto():
    base = {"origem": "Acme Ltda", "destino": "Beta SA", "tipo": "FORNECE"}

    def _confianca(valor) -> float:
        bruta = dict(base)
        if valor is not ...:
            bruta["confianca"] = valor
        return validar_triplas(
            [bruta],
            schema=SCHEMA,
            documento_id="doc-1",
            chunk_id="c0",
            extrator="llama3.1",
            provedor="ollama",
        )[0].confianca

    assert _confianca(...) == pytest.approx(0.5)
    assert _confianca("0.7") == pytest.approx(0.7)
    assert _confianca(1.7) == pytest.approx(1.0)
    assert _confianca(-0.4) == pytest.approx(0.0)
    assert _confianca("nao-numerica") == pytest.approx(0.5)


def test_validar_triplas_exige_proveniencia_obrigatoria():
    with pytest.raises(ValueError):
        validar_triplas(
            _relacoes(),
            schema=SCHEMA,
            documento_id="",
            chunk_id="c0",
            extrator="llama3.1",
            provedor="ollama",
        )
    with pytest.raises(ValueError):
        validar_triplas(
            _relacoes(),
            schema=SCHEMA,
            documento_id="doc-1",
            chunk_id="c0",
            extrator="",
            provedor="ollama",
        )


def test_validar_triplas_deduplica_mantendo_maior_confianca():
    brutas = [
        {"origem": "Acme Ltda", "destino": "Beta SA", "tipo": "FORNECE", "confianca": 0.4},
        {"origem": "  acme ltda ", "destino": "BETA SA", "tipo": "fornece", "confianca": 0.9},
    ]

    triplas = validar_triplas(
        brutas,
        schema=SCHEMA,
        documento_id="doc-1",
        chunk_id="c0",
        extrator="llama3.1",
        provedor="ollama",
    )

    assert len(triplas) == 1
    assert triplas[0].confianca == pytest.approx(0.9)
    assert triplas[0].tupla == ("Acme Ltda", "FORNECE", "Beta SA")


# ── Provedor local x externo ─────────────────────────────────────────


def test_provedor_externo_reconhece_local_e_api():
    assert provedor_externo("ollama") is None
    assert provedor_externo("Ollama") is None
    assert provedor_externo("google") == "google"
    assert provedor_externo("OpenAI") == "openai"


# ── Extrator local (padrao, sem politica) ────────────────────────────


def test_extrator_local_roda_sem_politica(tenant):
    roteador = RoteadorFalso("ollama", "llama3.1")
    extracao = ExtracaoFalsa()
    extrator = ExtratorGrafo(roteador=roteador, extrair_llm=extracao)

    triplas = extrator.extrair(
        tenant,
        documento_id="doc-1",
        chunk_id="c0",
        texto="Acme Ltda fornece insumos para Beta SA.",
        schema=SCHEMA,
    )

    assert extracao.chamadas == 1
    assert [t.tupla for t in triplas] == [("Acme Ltda", "FORNECE", "Beta SA")]
    assert triplas[0].provedor == "ollama"
    assert triplas[0].extrator == "llama3.1"
    assert not SecurityEvent.objects.filter(event_type__startswith="processamento_externo").exists()


# ── Gemini governado (mesma politica dos embeddings) ─────────────────


def test_gemini_sem_politica_nega_antes_do_llm(tenant):
    roteador = RoteadorFalso("google", "gemini-2.5-flash")
    extracao = ExtracaoFalsa()
    extrator = ExtratorGrafo(roteador=roteador, extrair_llm=extracao)

    with pytest.raises(ProcessamentoExternoNegado) as erro:
        extrator.extrair(
            tenant,
            documento_id="doc-1",
            chunk_id="c0",
            texto="Acme Ltda fornece insumos para Beta SA.",
            schema=SCHEMA,
        )

    assert extracao.chamadas == 0
    assert erro.value.provedor == "google"
    assert erro.value.motivo == "sem_politica"
    evento = _evento("processamento_externo_negado")
    assert evento.reason == "sem_politica"
    assert "gemini-2.5-flash" in evento.action
    assert "Acme" not in evento.action


def test_gemini_com_politica_envia_e_audita(tenant):
    PoliticaProcessamentoExterno.objects.create(habilitado=True, provedores_autorizados="gemini")
    roteador = RoteadorFalso("google", "gemini-2.5-flash")
    extracao = ExtracaoFalsa()
    extrator = ExtratorGrafo(roteador=roteador, extrair_llm=extracao)

    triplas = extrator.extrair(
        tenant,
        documento_id="doc-1",
        chunk_id="c0",
        texto="Acme Ltda fornece insumos para Beta SA.",
        schema=SCHEMA,
    )

    assert extracao.chamadas == 1
    assert triplas[0].provedor == "google"
    assert triplas[0].extrator == "gemini-2.5-flash"
    evento = _evento("processamento_externo_autorizado")
    assert evento.reason == "politica_autorizada"
    assert "extracao" in evento.action


def test_gemini_fora_da_lista_continua_negado(tenant):
    PoliticaProcessamentoExterno.objects.create(habilitado=True, provedores_autorizados="openai")
    roteador = RoteadorFalso("google", "gemini-2.5-flash")
    extracao = ExtracaoFalsa()
    extrator = ExtratorGrafo(roteador=roteador, extrair_llm=extracao)

    with pytest.raises(ProcessamentoExternoNegado) as erro:
        extrator.extrair(
            tenant,
            documento_id="doc-1",
            chunk_id="c0",
            texto="Acme Ltda fornece insumos para Beta SA.",
            schema=SCHEMA,
        )

    assert extracao.chamadas == 0
    assert erro.value.motivo == "provedor_nao_autorizado"
    assert _evento("processamento_externo_negado").reason == "provedor_nao_autorizado"
