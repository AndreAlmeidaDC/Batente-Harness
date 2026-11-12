# TRACE: 008-alta-coesao-baixo-acoplamento | Consulta de grafo via ''multi_hop''/KG do EpochDB (T030). | sha256:0296e034
"""Consulta de grafo via ``multi_hop``/KG do EpochDB (T030).

Remapeia ``consulta_grafo`` (Neo4j/Cypher) para o grafo de triplas do
EpochDB, preservando os dicionários legados que ``rag.geracao`` consome.
"""

from __future__ import annotations

from rag.services.grafo_epochdb import (
    consultar_entidades,
    consultar_relacoes,
    consultar_vizinhos,
)

TENANT = "00000000-0000-0000-0000-000000000001"
DEPARTAMENTO = "00000000-0000-0000-0000-000000000002"


class MemoriaFalsa:
    def __init__(self, id, text, triplas, fonte="manual"):
        self.id = id
        self.text = text
        self.metadata = {"fonte": fonte}
        self.triples = triplas


MEMORIAS = [
    MemoriaFalsa(
        "m1",
        "Reembolso de despesas acima de 500 reais exige nota fiscal.",
        [("reembolso", "exige", "nota_fiscal"), ("reembolso", "aplica-se-a", "despesa")],
    ),
    MemoriaFalsa(
        "m2",
        "Aprovacao da despesa pelo gerente do departamento.",
        [("despesa", "aprovada-por", "gerente")],
    ),
]


class RepositorioFalso:
    def __init__(self, chamadas):
        self.chamadas = chamadas

    def buscar_grafo(self, consulta, *, saltos=2, limite=5, filtros=None):
        self.chamadas.append((consulta, saltos, limite, filtros))
        return list(MEMORIAS[:limite])


def _fabrica(chamadas, namespaces=None):
    def _criar(tenant_id, namespace):
        if namespaces is not None:
            namespaces.append((tenant_id, namespace))
        return RepositorioFalso(chamadas)

    return _criar


def test_consultar_entidades_filtra_por_termo_e_preserva_forma_legada():
    chamadas: list = []
    entidades = consultar_entidades(
        tenant_id=TENANT,
        department_id=DEPARTAMENTO,
        termo="reembolso",
        fabrica=_fabrica(chamadas),
    )
    assert chamadas[0][1] == 2
    nomes = [e["nome"] for e in entidades]
    assert "reembolso" in nomes
    assert "gerente" not in nomes
    entidade = entidades[0]
    assert set(entidade) == {"nome", "tipos", "descricao", "freq"}


def test_consultar_entidades_sem_termo_lista_todas():
    entidades = consultar_entidades(
        tenant_id=TENANT, department_id=DEPARTAMENTO, fabrica=_fabrica([])
    )
    assert {e["nome"] for e in entidades} == {"reembolso", "nota_fiscal", "despesa", "gerente"}


def test_consultar_relacoes_devolve_triplas_como_legado():
    relacoes = consultar_relacoes(
        tenant_id=TENANT, department_id=DEPARTAMENTO, fabrica=_fabrica([])
    )
    assert ("reembolso", "exige", "nota_fiscal") in [
        (r["origem"], r["tipo"], r["destino"]) for r in relacoes
    ]
    relacao = relacoes[0]
    assert set(relacao) == {"origem", "tipo", "destino", "strength", "descricao"}


def test_consultar_vizinhos_retorna_so_triplas_da_entidade():
    vizinhos = consultar_vizinhos(
        tenant_id=TENANT,
        department_id=DEPARTAMENTO,
        entidade="despesa",
        fabrica=_fabrica([]),
    )
    assert vizinhos
    for vizinho in vizinhos:
        assert "despesa" in (vizinho["origem"], vizinho["destino"])


def test_falha_do_servidor_tem_fallback_gracioso():
    from rag.contracts import ServidorIndisponivel

    class RepositorioQuebrado:
        def buscar_grafo(self, *args, **kwargs):
            raise ServidorIndisponivel("fora do ar")

    fabrica = lambda tenant_id, namespace: RepositorioQuebrado()  # noqa: E731
    assert consultar_entidades(tenant_id=TENANT, department_id=DEPARTAMENTO, fabrica=fabrica) == []
    assert consultar_relacoes(tenant_id=TENANT, department_id=DEPARTAMENTO, fabrica=fabrica) == []
    assert (
        consultar_vizinhos(
            tenant_id=TENANT, department_id=DEPARTAMENTO, entidade="x", fabrica=fabrica
        )
        == []
    )


def test_escopo_do_departamento_vai_no_namespace_e_nos_filtros():
    chamadas: list = []
    namespaces: list = []
    consultar_relacoes(
        tenant_id=TENANT, department_id=DEPARTAMENTO, fabrica=_fabrica(chamadas, namespaces)
    )
    assert namespaces == [(TENANT, f"departamento:{DEPARTAMENTO}")]
    assert chamadas, "esperava chamada ao multi_hop"
    filtros = chamadas[0][3]
    assert filtros.get("tenant_id") == TENANT
