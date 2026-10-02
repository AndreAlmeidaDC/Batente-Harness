"""Fixtures dos testes de RAG (isolamento do banco de embeddings).

`rag.base_vetorial_pgvector` escreve direto no Postgres — que **não** é
rollback pelo test DB do Django. Sem o restore-point abaixo, cada execução
deixa linhas para tenants que somem no rollback: o próximo teste passa a ler
lixo da rodada anterior (foi o que poluiu `test_camadas` na validação da
fase 7). A fixture snapshot o `id` das linhas antes do teste e apaga só o que
o teste criou, preservando dados de dev.
"""

import pytest


def _ids_existentes() -> set:
    from rag.base_vetorial_pgvector import _get_pg_connection

    try:
        conn = _get_pg_connection()
    except Exception:  # sem Postgres no ambiente: nada a isolar
        return set()
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM rag_embeddings")
        ids = {str(linha[0]) for linha in cur.fetchall()}
    conn.close()
    return ids


@pytest.fixture(autouse=True)
def pgvector_isolado():
    """Apaga, ao fim do teste, apenas os embeddings criados por ele.

    Autouse em `rag/tests`: qualquer teste que escreva no pgvector (presente
    ou futuro) fica hermético e não deixa resíduo no Postgres de dev. Sem
    Postgres no ambiente, a fixture vira no-op.
    """
    antes = _ids_existentes()
    yield
    try:
        from rag.base_vetorial_pgvector import _get_pg_connection

        conn = _get_pg_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM rag_embeddings")
            depois = {str(linha[0]) for linha in cur.fetchall()}
            novos = list(depois - antes)
            if novos:
                cur.execute("DELETE FROM rag_embeddings WHERE id = ANY(%s)", (novos,))
                conn.commit()
        conn.close()
    except Exception:  # pragma: no cover - cleanup é best-effort
        pass
