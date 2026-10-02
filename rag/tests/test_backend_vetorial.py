# TRACE: 008-alta-coesao-baixo-acoplamento | itens 5+6 backend vetorial | sha256:9c75b9a1
"""Seletor de backend vetorial e dimensão do ChromaDB (itens 5 e 6).

Garante que o modo SQLite/Chroma nunca importa pgvector, que os dois
backends satisfazem o contrato ``BaseVetorial`` e que o ``upsert`` do Chroma
grava vetores na MESMA dimensão da busca (item 6 — 1024, não os 384
default do Chroma).
"""

import pytest
from django.test import override_settings

from rag import backend_vetorial
from rag.backend_vetorial import MEMBROS, BaseVetorial, escolher_backend, obter_backend


def test_seletor_escolhe_chroma_sem_postgres():
    """Item 5: DATABASES SQLite (dev) escolhe o backend Chroma, sem psycopg."""
    with override_settings(
        RAG_BACKEND_VETORIAL="",
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3"}},
    ):
        assert escolher_backend() == "chroma"
        backend = obter_backend()
        assert backend.__name__ == "rag.base_vetorial"


def test_seletor_escolhe_pgvector_com_postgres():
    with override_settings(
        RAG_BACKEND_VETORIAL="",
        DATABASES={"default": {"ENGINE": "django.db.backends.postgresql"}},
    ):
        assert escolher_backend() == "pgvector"
        assert obter_backend().__name__ == "rag.base_vetorial_pgvector"


def test_ajuste_explicito_vence_o_motor_do_banco():
    with override_settings(
        RAG_BACKEND_VETORIAL="chroma",
        DATABASES={"default": {"ENGINE": "django.db.backends.postgresql"}},
    ):
        assert escolher_backend() == "chroma"


def test_ajuste_desconhecido_falha_alto():
    with override_settings(RAG_BACKEND_VETORIAL="weaviate"):
        with pytest.raises(ValueError, match="RAG_BACKEND_VETORIAL desconhecido"):
            escolher_backend()


def test_interface_comum_dos_backends():
    """Item 5: os dois módulos satisfazem o Protocol BaseVetorial."""
    import rag.base_vetorial as chroma
    import rag.base_vetorial_pgvector as pgvector

    for modulo in (chroma, pgvector):
        faltantes = [m for m in MEMBROS if not callable(getattr(modulo, m, None))]
        assert not faltantes, f"{modulo.__name__} sem {faltantes}"
        assert isinstance(modulo, BaseVetorial)


def test_modulo_do_seletor_nao_importa_pgvector_no_import():
    """O módulo do seletor é import-lazy: nenhum import estático de backend."""
    import ast
    from pathlib import Path

    arvore = ast.parse(Path(backend_vetorial.__file__).read_text(encoding="utf-8"))
    importados: list[str] = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            importados.extend(alias.name for alias in no.names)
        elif isinstance(no, ast.ImportFrom) and no.module:
            importados.append(no.module)

    assert not any(nome.startswith("psycopg") for nome in importados)
    assert "rag.base_vetorial_pgvector" not in importados
    assert "rag.base_vetorial" not in importados


def test_inserir_e_consultar_mesmas_dimensoes(db, monkeypatch):
    """Item 6: o upsert do Chroma usa o mesmo modelo/dimensão da busca.

    Antes da correção o Chroma aplicava o próprio modelo (384 dims) e a
    busca com o modelo do app (1024) estourava; agora os dois lados usam o
    mesmo vetor — aqui simulado com um fake determinístico de 1024 dims.
    """
    import chromadb

    from rag import base_vetorial, embeddings

    # mesmo client efêmero de test_isolamento.py (settings idênticas: o
    # chromadb compartilha o sistema por identificador e recusa settings divergentes)
    cliente = chromadb.EphemeralClient()
    monkeypatch.setattr(base_vetorial, "_client", cliente)
    monkeypatch.setattr(base_vetorial, "_colecao", None)

    def fakes_embeddings(textos, **_kwargs):
        return [[0.25] * 1024 for _ in textos]

    monkeypatch.setattr(embeddings, "gerar_embeddings", fakes_embeddings)
    monkeypatch.setattr(embeddings, "gerar_embedding", lambda _texto, **_k: [0.25] * 1024)

    tenant_id = "11111111-1111-1111-1111-111111111111"
    department_id = "22222222-2222-2222-2222-222222222222"

    ids = base_vetorial.inserir_chunks(
        tenant_id=tenant_id,
        department_id=department_id,
        escopo="departamento",
        chunks=[
            {
                "chroma_id": "c-item6",
                "texto": "documento de teste do item 6",
                "source_reference": "teste.md",
            }
        ],
    )
    assert ids == ["c-item6"]

    # a coleção guardou 1024 dims (modelo do app), não os 384 default
    guardado = base_vetorial.obter_colecao().get(ids=["c-item6"], include=["embeddings"])
    assert len(guardado["embeddings"][0]) == 1024

    itens = base_vetorial.consultar_vetores(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta="documento de teste do item 6",
        top_k=5,
    )
    assert itens, "a busca no mesmo modelo deveria encontrar o chunk"
    assert itens[0]["chroma_id"] == "c-item6"

    base_vetorial.apagar_por_escopo(
        tenant_id=tenant_id, escopo="departamento", department_id=department_id
    )
    assert backend_vetorial.escolher_backend() in ("chroma", "pgvector")
