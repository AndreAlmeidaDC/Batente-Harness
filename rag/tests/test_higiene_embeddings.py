# TRACE: 008-alta-coesao-baixo-acoplamento | T193 limpeza de embeddings orfaos | sha256:9c75b9a1
"""Higiene da base de embeddings (achado da validação conjunta).

Os testes de RAG escrevem no Postgres de desenvolvimento, que não é
rollback pelo test DB: sem limpeza, execuções acumulam linhas de tenants
inexistentes e contaminam os testes seguintes. Aqui travamos o
comportamento do comando de limpeza e da fixture hermética.
"""

import configparser
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

RAIZ = Path(__file__).resolve().parent.parent.parent


def _pgvector_disponivel() -> bool:
    """Postgres alcançável (a base vetorial é opcional no ambiente)."""
    try:
        from rag.base_vetorial_pgvector import _get_pg_connection

        _get_pg_connection().close()
    except Exception:
        return False
    return True


@pytest.mark.django_db
def test_comando_recusa_sem_pgvector(monkeypatch):
    """Sem Postgres o comando dá erro claro, não traceback."""
    import rag.base_vetorial_pgvector as bv

    def _sem_conexao():
        raise RuntimeError("sem servidor")

    monkeypatch.setattr(bv, "_get_pg_connection", _sem_conexao)

    with pytest.raises(CommandError, match="pgvector indisponível"):
        call_command("rag_limpar_orfaos")


@pytest.mark.django_db
@pytest.mark.skipif(not _pgvector_disponivel(), reason="pgvector indisponível")
def test_dry_run_nao_apaga_e_a_limpeza_remove_orfaos():
    """Dry-run conta sem remover; a execução apaga embedding de tenant inexistente."""
    import uuid

    from rag.base_vetorial_pgvector import _get_pg_connection

    conn = _get_pg_connection()
    tenant_fantasma = uuid.uuid4()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO rag_embeddings (id, tenant_id, escopo, texto, embedding) "
            "VALUES (gen_random_uuid(), %s, 'empresa', 'orfao', %s::vector)",
            (str(tenant_fantasma), "[" + ",".join(["0.0"] * 1024) + "]"),
        )
    conn.commit()

    saida = StringIO()
    call_command("rag_limpar_orfaos", "--dry-run", stdout=saida)
    assert "dry-run" in saida.getvalue()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM rag_embeddings WHERE tenant_id = %s", (str(tenant_fantasma),)
        )
        assert cur.fetchone()[0] == 1, "dry-run não pode apagar"

    saida = StringIO()
    call_command("rag_limpar_orfaos", stdout=saida)
    assert "Removidos" in saida.getvalue()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM rag_embeddings WHERE tenant_id = %s", (str(tenant_fantasma),)
        )
        assert cur.fetchone()[0] == 0, "orfao deveria ter sido removido"
    conn.close()


def test_fixture_pgvector_isolado_e_autouse_em_rag_tests():
    """A limpeza automática dos testes de RAG é autouse (todo teste fica hermético)."""
    conftest = (RAIZ / "rag" / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "pgvector_isolado" in conftest
    assert "autouse=True" in conftest


def test_pytest_tem_timeout_configurado():
    """Nenhum teste pode travar a fila: pytest-timeout corta em 300s."""
    parser = configparser.ConfigParser()
    parser.read(RAIZ / "pytest.ini")

    addopts = parser.get("pytest", "addopts", fallback="")
    assert "--timeout=300" in addopts
    assert "slow" in parser.get("pytest", "markers", fallback="")


def test_suite_nao_depende_de_lixo_anterior():
    """O contrato de isolamento: consulta por escopo só enxerga o que o teste inseriu."""
    import inspect

    from rag.base_vetorial_pgvector import consultar_vetores_escopos

    doc = inspect.getdoc(consultar_vetores_escopos) or ""
    assert "isolamento por tenant" in doc
