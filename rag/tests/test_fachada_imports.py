# TRACE: 008-alta-coesao-baixo-acoplamento | Teste de vazamento: só a fachada 'rag/services/' fala com os stores. | sha256:af30739e
"""Teste de vazamento: só a fachada `rag/services/` fala com os stores.

Garante o princípio "fachada única" (D-01) da feature 009: nenhum módulo de
produção do app `rag/` fora de `services/` importa `epochdb`, `chromadb`,
`neo4j` ou `pgvector`. Os backends legados ficam numa allowlist explícita
que **só pode encolher** — some por completo ao fim das FASEs 3-5.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ_RAG = Path(__file__).resolve().parents[1]
RAIZ_PROJETO = RAIZ_RAG.parent

BIBLIOTECAS_PROIBIDAS = frozenset({"epochdb", "chromadb", "neo4j", "pgvector"})

#: Allowlist legada: vazia desde a FASE 5 (T051 removeu o pgvector; T031
#: removeu neo4j e T040 o chroma). Nenhum módulo de produção importa store
#: legado; epochdb não tem allowlist: ele é exclusivo da fachada nova.
LEGADO_AUTORIZADO: dict[str, frozenset[str]] = {}


def _modulo_de_producao(caminho: Path) -> bool:
    partes = caminho.relative_to(RAIZ_RAG).parts
    return "tests" not in partes and "__pycache__" not in partes


def _bibliotecas_importadas(caminho: Path) -> set[str]:
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    achadas: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            nomes = [alias.name for alias in no.names]
        elif isinstance(no, ast.ImportFrom) and no.module:
            nomes = [no.module]
        else:
            continue
        for nome in nomes:
            raiz = nome.split(".", 1)[0]
            if raiz in BIBLIOTECAS_PROIBIDAS:
                achadas.add(raiz)
    return achadas


def _modulos_de_producao() -> dict[str, set[str]]:
    encontrados: dict[str, set[str]] = {}
    for caminho in sorted(RAIZ_RAG.rglob("*.py")):
        if not _modulo_de_producao(caminho):
            continue
        importadas = _bibliotecas_importadas(caminho)
        if importadas:
            rel = caminho.relative_to(RAIZ_PROJETO).as_posix()
            encontrados[rel] = importadas
    return encontrados


def _permitidas_para(rel: str) -> frozenset[str]:
    """Stores que este módulo pode importar: a fachada usa epochdb; o legado, o seu."""
    if rel.startswith("rag/services/"):
        return LEGADO_AUTORIZADO.get(rel, frozenset()) | {"epochdb"}
    return LEGADO_AUTORIZADO.get(rel, frozenset())


def test_so_a_fachada_e_a_allowlist_legada_importam_os_stores():
    violacoes = {}
    for rel, importadas in _modulos_de_producao().items():
        extras = importadas - _permitidas_para(rel)
        if extras:
            violacoes[rel] = sorted(extras)

    assert not violacoes, (
        "módulos fora de rag/services/ importando stores: "
        f"{violacoes} (mova para services/ ou apague o legado)"
    )


def test_epochdb_so_e_importado_pela_fachada():
    violacoes = {
        rel
        for rel, importadas in _modulos_de_producao().items()
        if "epochdb" in importadas and not rel.startswith("rag/services/")
    }

    assert not violacoes, f"epochdb importado fora de rag/services/: {sorted(violacoes)}"


def test_fachada_nova_nao_depende_dos_stores_legados():
    servicos = {rel for rel in _modulos_de_producao() if rel.startswith("rag/services/")}
    herancas = {
        rel: sorted(_bibliotecas_importadas(RAIZ_PROJETO / rel) - {"epochdb"}) for rel in servicos
    }
    herancas = {rel: libs for rel, libs in herancas.items() if libs}

    assert not herancas, f"rag/services/ importando store legado: {herancas}"


def test_allowlist_legada_somente_cobre_arquivos_existentes():
    """Sem entrada morta: allowlist encolhe junto com as FASEs 3-5."""
    existentes = {rel for rel in LEGADO_AUTORIZADO if (RAIZ_PROJETO / rel).exists()}

    assert existentes == set(LEGADO_AUTORIZADO), (
        "allowlist com arquivo apagado: remova a entrada "
        f"{sorted(set(LEGADO_AUTORIZADO) - existentes)}"
    )
