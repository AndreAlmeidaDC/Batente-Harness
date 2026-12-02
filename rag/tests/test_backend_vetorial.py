# TRACE: 008-alta-coesao-baixo-acoplamento | Seletor de backend vetorial e dimensão do ChromaDB (itens 5 e 6). | sha256:b211ab69
"""Contrato do backend vetorial único (T051, feature 009).

Sem seletor e sem flags: ``obter_backend`` devolve a fachada EpochDB, que
satisfaz o Protocol ``BaseVetorial`` com import lazy (nenhum store
importado no topo do módulo).
"""

from rag import backend_vetorial
from rag.backend_vetorial import MEMBROS, BaseVetorial, obter_backend


def test_obter_backend_devolve_a_fachada_epochdb():
    """T051: único backend, sem seletor nem flag."""
    modulo = obter_backend()
    assert modulo.__name__ == "rag.services.fachada_vetorial_epochdb"
    assert isinstance(modulo, BaseVetorial)


def test_fachada_satisfaz_o_contrato():
    """Toda função do contrato existe e é chamável na fachada."""
    from rag.services import fachada_vetorial_epochdb as fachada

    faltantes = [m for m in MEMBROS if not callable(getattr(fachada, m, None))]
    assert not faltantes
    assert isinstance(fachada, BaseVetorial)


def test_modulo_nao_importa_stores_no_topo():
    """Nenhum import estático de store no módulo da fachada pública."""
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
    assert "chromadb" not in importados
    assert "pgvector" not in importados
    assert "neo4j" not in importados
