# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de dimensão e modelo de embeddings por tenant (T142). | sha256:d8bc3625
"""Testes de dimensão e modelo de embeddings por tenant (T142).

Nenhum modelo produz dimensão incompatível: todo choice tem dimensão
declarada, a validação única (view + clean) rejeita o que não casa com o
índice e a guarda de runtime barra vetor errado antes do EpochDB.
100% offline; execução conjunta na rodada final.
"""

import pytest
from django.core.exceptions import ValidationError

from rag import config
from rag.embeddings import DIMENSOES_MODELOS, erro_dimensao_modelo, gerar_embeddings
from rag.erros import DimensaoEmbeddingIncompativel
from rag.models import EMBEDDING_MODEL_CHOICES, TenantRagConfig


def test_todos_os_choices_tem_dimensao_declarada():
    chaves = {valor for valor, _rotulo in EMBEDDING_MODEL_CHOICES}
    assert chaves == set(DIMENSOES_MODELOS)


def test_modelo_padrao_casa_com_indice():
    assert config.MODELO_EMBEDDINGS == "intfloat/multilingual-e5-large"
    assert config.DIMENSAO_VETORIAL == 1024
    assert DIMENSOES_MODELOS[config.MODELO_EMBEDDINGS] == config.DIMENSAO_VETORIAL


def test_erro_dimensao_aceita_modelo_compativel():
    assert erro_dimensao_modelo("intfloat/multilingual-e5-large") is None
    assert erro_dimensao_modelo("api_openai") is None
    assert erro_dimensao_modelo("api_anthropic") is None
    assert erro_dimensao_modelo("api_cohere") is None


def test_erro_dimensao_rejeita_modelo_incompativel():
    erro = erro_dimensao_modelo("api_google")
    assert erro is not None
    assert "768" in erro
    assert str(config.DIMENSAO_VETORIAL) in erro
    assert erro_dimensao_modelo("api_huggingface") is not None


def test_erro_dimensao_rejeita_modelo_desconhecido():
    erro = erro_dimensao_modelo("modelo-inexistente")
    assert erro is not None
    assert "invalido" in erro


def test_clean_rejeita_dimensao_incompativel():
    cfg = TenantRagConfig(modelo_embeddings="api_huggingface")
    with pytest.raises(ValidationError) as excinfo:
        cfg.clean()
    assert "modelo_embeddings" in excinfo.value.error_dict


def test_clean_aceita_modelo_compativel():
    cfg = TenantRagConfig(modelo_embeddings="intfloat/multilingual-e5-large")
    cfg.clean()


def test_guarda_runtime_rejeita_vetor_com_dimensao_errada(monkeypatch):
    class _VetorFalso:
        def __init__(self, dim):
            self._dim = dim

        def tolist(self):
            return [0.0] * self._dim

    class _ModeloFalso:
        def embed(self, preparados, batch_size=32):
            for _ in preparados:
                yield _VetorFalso(768)

    monkeypatch.setattr(
        "rag.embeddings._carregar_modelo", lambda tenant=None: ("falso", _ModeloFalso())
    )
    with pytest.raises(DimensaoEmbeddingIncompativel) as excinfo:
        gerar_embeddings(["texto de teste"])
    assert "768" in str(excinfo.value)
    assert str(config.DIMENSAO_VETORIAL) in str(excinfo.value)


def test_guarda_runtime_aceita_dimensao_correta(monkeypatch):
    class _VetorFalso:
        def tolist(self):
            return [0.0] * config.DIMENSAO_VETORIAL

    class _ModeloFalso:
        def embed(self, preparados, batch_size=32):
            for _ in preparados:
                yield _VetorFalso()

    monkeypatch.setattr(
        "rag.embeddings._carregar_modelo", lambda tenant=None: ("falso", _ModeloFalso())
    )
    vetores = gerar_embeddings(["texto de teste"])
    assert len(vetores) == 1
    assert len(vetores[0]) == config.DIMENSAO_VETORIAL
