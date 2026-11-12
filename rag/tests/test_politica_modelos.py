# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da política fail-closed de processamento externo (RF-11/RN-02). | sha256:0591ce3f
"""Testes da política fail-closed de processamento externo (RF-11/RN-02).

Cobre T008: permissão corporativa persistida, precedência sobre a
configuração do tenant, fingerprint do índice, auditoria da decisão sem
conteúdo/chave e a garantia de que uma negativa não dispara rede (nem
vault, nem provedor).
"""

from __future__ import annotations

import json

import pytest
from django.test import Client, override_settings
from django.urls import reverse

from multi_tenant.models import Tenant
from permissoes.models import SecurityEvent
from rag import config, embeddings
from rag.erros import ModeloSemSegredo, ProcessamentoExternoNegado
from rag.models import PoliticaProcessamentoExterno, TenantRagConfig
from rag.services.politica_modelos import (
    decidir_envio,
    politica_vigente,
    registrar_decisao,
    segredo_do_provedor,
)

pytestmark = pytest.mark.django_db

MODELO_LOCAL = "intfloat/multilingual-e5-large"
MODELO_GEMINI = "api_google"


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Politica")


def _politica(**kwargs):
    padrao = {"habilitado": True, "provedores_autorizados": "gemini"}
    padrao.update(kwargs)
    return PoliticaProcessamentoExterno.objects.create(**padrao)


def _decidir(tenant, *, modelo=MODELO_GEMINI, provedor_externo="google"):
    return decidir_envio(
        tenant,
        modelo=modelo,
        provedor_externo=provedor_externo,
        dimensao=config.DIMENSAO_VETORIAL,
    )


# ── Decisão (fail-closed) ────────────────────────────────────────────


def test_ausencia_de_politica_nega_processamento_externo(tenant):
    assert politica_vigente() is None

    decisao = _decidir(tenant)

    assert decisao.permitido is False
    assert decisao.motivo == "sem_politica"
    assert decisao.provedor_externo == "google"


def test_politica_negada_prevalece_sobre_configuracao_do_tenant(tenant):
    _politica(habilitado=False, provedores_autorizados="gemini")
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-que-nao-libera",
    )

    decisao = _decidir(tenant)

    assert decisao.permitido is False
    assert decisao.motivo == "politica_negada"


def test_provedor_fora_da_lista_autorizada_e_negado(tenant):
    _politica(habilitado=True, provedores_autorizados="gemini")

    decisao = _decidir(tenant, modelo="api_openai", provedor_externo="openai")

    assert decisao.permitido is False
    assert decisao.motivo == "provedor_nao_autorizado"


def test_gemini_autorizado_corresponde_ao_provedor_google(tenant):
    _politica(habilitado=True, provedores_autorizados="gemini")

    decisao = _decidir(tenant)

    assert decisao.permitido is True
    assert decisao.motivo == "politica_autorizada"


def test_modelo_local_e_sempre_permitido_sem_politica(tenant):
    decisao = _decidir(tenant, modelo=MODELO_LOCAL, provedor_externo=None)

    assert decisao.permitido is True
    assert decisao.motivo == "modelo_local"
    assert decisao.externo is False


def test_fingerprint_da_decisao_casa_com_o_indice(tenant):
    decisao = _decidir(tenant, modelo=MODELO_LOCAL, provedor_externo=None)

    assert decisao.fingerprint == config.fingerprint_indice(MODELO_LOCAL, config.DIMENSAO_VETORIAL)


# ── Segredo do provedor (app/vault, nunca no request) ────────────────


def test_segredo_vem_do_vault_quando_ha_referencia(tenant):
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-antiga-app",
        embedding_vault_ref="tenant1:google:abc123",
    )

    class _VaultFalso:
        def __init__(self):
            self.refs = []

        def get_secret(self, vault_ref):
            self.refs.append(vault_ref)
            return "chave-nova-vault"

    vault = _VaultFalso()

    assert segredo_do_provedor(tenant, vault=vault) == "chave-nova-vault"
    assert vault.refs == ["tenant1:google:abc123"]


def test_segredo_caia_na_configuracao_do_app_sem_tocar_vault(tenant):
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-so-app",
    )

    class _VaultFalso:
        def __init__(self):
            self.refs = []

        def get_secret(self, vault_ref):  # pragma: no cover - não pode ser chamado
            self.refs.append(vault_ref)
            return "nao-deveria"

    vault = _VaultFalso()

    assert segredo_do_provedor(tenant, vault=vault) == "chave-so-app"
    assert vault.refs == []


def test_segredo_ausente_nao_vira_chave_vazia(tenant):
    TenantRagConfig.objects.create(tenant=tenant, modelo_embeddings=MODELO_GEMINI)

    with pytest.raises(ModeloSemSegredo):
        segredo_do_provedor(tenant)


# ── Negativa não dispara rede (T008) ─────────────────────────────────


def test_gerar_embeddings_negado_falha_antes_de_carregar_modelo_ou_rede(tenant, monkeypatch):
    _politica(habilitado=False, provedores_autorizados="gemini")
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-secreta",
    )
    contadores = {"carregar": 0, "api": 0}

    def _carregar(tenant=None):
        contadores["carregar"] += 1
        return MODELO_GEMINI, {
            "type": "api",
            "provider": "google",
            "api_key": "chave-secreta",
            "model_name": MODELO_GEMINI,
        }

    def _api(*args, **kwargs):
        contadores["api"] += 1
        return []

    monkeypatch.setattr(embeddings, "_carregar_modelo", _carregar)
    monkeypatch.setattr(embeddings, "_gerar_embeddings_api_sync", _api)

    with pytest.raises(ProcessamentoExternoNegado):
        embeddings.gerar_embeddings(["conteudo confidencial"], tenant=tenant)

    assert contadores == {"carregar": 0, "api": 0}


def test_negativa_e_auditada_sem_conteudo_nem_chave(tenant, monkeypatch):
    _politica(habilitado=False, provedores_autorizados="gemini")
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-secreta",
    )
    monkeypatch.setattr(
        embeddings, "_carregar_modelo", lambda tenant=None: (_ for _ in ()).throw(AssertionError())
    )

    with pytest.raises(ProcessamentoExternoNegado):
        embeddings.gerar_embeddings(["conteudo confidencial"], tenant=tenant)

    evento = SecurityEvent.objects.get(event_type="processamento_externo_negado")
    texto = f"{evento.action} {evento.reason}"
    assert "chave-secreta" not in texto
    assert "conteudo confidencial" not in texto
    assert str(tenant.id) in texto


def test_modelo_local_nao_gera_evento_de_politica(tenant, monkeypatch):
    monkeypatch.setattr(
        embeddings,
        "_carregar_modelo",
        lambda tenant=None: (MODELO_LOCAL, _ModeloLocalFalso()),
    )
    monkeypatch.setattr(embeddings, "_validar_dimensao", lambda vetores: None)

    embeddings.gerar_embeddings(["texto local"], tenant=tenant)

    assert not SecurityEvent.objects.filter(event_type__startswith="processamento_externo").exists()


class _ModeloLocalFalso:
    def embed(self, preparados, batch_size=32):
        class _Vetor:
            def tolist(self):
                return [0.0] * config.DIMENSAO_VETORIAL

        for _ in preparados:
            yield _Vetor()


# ── Auditoria da decisão ─────────────────────────────────────────────


def test_decisao_negada_registra_evento_de_seguranca(tenant):
    decisao = _decidir(tenant)  # sem política → negado

    registrar_decisao(decisao)

    evento = SecurityEvent.objects.get(event_type="processamento_externo_negado")
    assert str(tenant.id) in evento.action
    assert evento.reason == "sem_politica"


def test_decisao_autorizada_registra_evento_de_seguranca(tenant):
    _politica()
    decisao = _decidir(tenant)

    registrar_decisao(decisao)

    evento = SecurityEvent.objects.get(event_type="processamento_externo_autorizado")
    assert evento.reason == "politica_autorizada"
    assert str(tenant.id) in evento.action


def test_decisao_de_modelo_local_registra_apenas_log(tenant):
    decisao = _decidir(tenant, modelo=MODELO_LOCAL, provedor_externo=None)

    registrar_decisao(decisao)

    assert not SecurityEvent.objects.exists()


# ── View: contrato 403 provedor_nao_autorizado ───────────────────────


def test_view_de_embed_retorna_403_quando_politica_nega(tenant, monkeypatch, caplog):
    _politica(habilitado=False, provedores_autorizados="gemini")
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-secreta",
    )
    chamadas = []
    monkeypatch.setattr(
        embeddings,
        "_carregar_modelo",
        lambda tenant=None: chamadas.append(1) or (MODELO_GEMINI, {}),
    )

    with override_settings(RAG_EMBED_TOKEN="", DEBUG=True):
        resposta = Client().post(
            reverse("rag:embed_interno"),
            data=json.dumps({"tenant": str(tenant.id), "textos": ["conteudo"], "consulta": False}),
            content_type="application/json",
        )

    assert resposta.status_code == 403
    assert resposta.json() == {"erro": "provedor_nao_autorizado"}
    assert chamadas == []
    assert "chave-secreta" not in caplog.text


def test_view_de_embed_nao_devolve_nem_loga_o_segredo(tenant, monkeypatch, caplog):
    _politica()
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key="chave-secreta",
    )
    monkeypatch.setattr(
        embeddings,
        "_gerar_embeddings_api_sync",
        lambda *args, **kwargs: [[0.0] * config.DIMENSAO_VETORIAL],
    )

    with override_settings(RAG_EMBED_TOKEN="", DEBUG=True):
        resposta = Client().post(
            reverse("rag:embed_interno"),
            data=json.dumps({"tenant": str(tenant.id), "textos": ["conteudo"], "consulta": False}),
            content_type="application/json",
        )

    assert resposta.status_code == 200
    corpo = resposta.content.decode()
    assert "chave-secreta" not in corpo
    assert "chave-secreta" not in caplog.text
