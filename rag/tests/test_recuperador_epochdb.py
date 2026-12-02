# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do orquestrador de recuperação por namespace EpochDB. | sha256:f679cb70
"""Testes do orquestrador de recuperação por namespace EpochDB."""

from dataclasses import dataclass

from rag.services.escopo_epochdb import FonteRecuperacao
from rag.services.recuperador_epochdb import RecuperadorRagEpochDB

TENANT_ID = "00000000-0000-0000-0000-000000000001"
AGENTE_ID = "00000000-0000-0000-0000-000000000002"
SESSAO_ID = "00000000-0000-0000-0000-000000000003"
DEPARTAMENTO_ID = "00000000-0000-0000-0000-000000000004"


@dataclass
class MemoriaFalsa:
    id: str
    text: str
    metadata: dict
    triples: list


class RepositorioFalso:
    def __init__(self, namespace, chamadas):
        self.namespace = namespace
        self.chamadas = chamadas

    def buscar(self, consulta, *, limite, filtros):
        self.chamadas.append((self.namespace, consulta, limite, filtros))
        nome = self.namespace.split(":", 1)[0]
        return [
            MemoriaFalsa(
                id=f"{nome}-{indice}",
                text=f"{nome} posição {indice}",
                metadata={"origem": nome},
                triples=[],
            )
            for indice in range(1, 3)
        ]


def test_recuperador_consulta_somente_fontes_autorizadas_e_intercala():
    chamadas = []
    fontes = [
        FonteRecuperacao("sessao", "sessao:agente:sessao", {"tenant_id": TENANT_ID}),
        FonteRecuperacao(
            "departamento",
            f"departamento:{DEPARTAMENTO_ID}",
            {"tenant_id": TENANT_ID, "department_id": DEPARTAMENTO_ID},
        ),
        FonteRecuperacao("empresa", "empresa", {"tenant_id": TENANT_ID}),
    ]
    recuperador = RecuperadorRagEpochDB(
        fabrica_repositorio=lambda tenant_id, namespace: RepositorioFalso(namespace, chamadas),
        resolver_fontes=lambda **kwargs: fontes,
    )

    resultados = recuperador.buscar(
        tenant_id=TENANT_ID,
        agente_id=AGENTE_ID,
        sessao_id=SESSAO_ID,
        departamento_id=DEPARTAMENTO_ID,
        consulta="qual é o procedimento?",
        camadas=["departamento", "empresa"],
        limite=4,
    )

    assert [chamada[0] for chamada in chamadas] == [
        "sessao:agente:sessao",
        f"departamento:{DEPARTAMENTO_ID}",
        "empresa",
    ]
    assert [resultado.fonte for resultado in resultados] == [
        "sessao",
        "departamento",
        "empresa",
        "sessao",
    ]
    assert [resultado.texto for resultado in resultados] == [
        "sessao posição 1",
        "departamento posição 1",
        "empresa posição 1",
        "sessao posição 2",
    ]


def test_recuperador_retorna_origem_e_metadados_para_auditoria():
    fonte = FonteRecuperacao("sessao", "sessao:a:b", {"tenant_id": TENANT_ID})
    recuperador = RecuperadorRagEpochDB(
        fabrica_repositorio=lambda tenant_id, namespace: RepositorioFalso(namespace, []),
        resolver_fontes=lambda **kwargs: [fonte],
    )

    resultado = recuperador.buscar(
        tenant_id=TENANT_ID,
        agente_id=AGENTE_ID,
        sessao_id=SESSAO_ID,
        departamento_id=DEPARTAMENTO_ID,
        consulta="consulta",
        camadas=[],
        limite=1,
    )[0]

    assert resultado.id == "sessao-1"
    assert resultado.fonte == "sessao"
    assert resultado.namespace == "sessao:a:b"
    assert resultado.metadados == {"origem": "sessao"}
    assert resultado.triplas == ()
