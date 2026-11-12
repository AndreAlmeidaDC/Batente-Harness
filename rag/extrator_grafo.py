# TRACE: 008-alta-coesao-baixo-acoplamento | Extrator de grafo separado do embedder (RN-10, RF-12). | sha256:39fb6302
# TRACE: 008-alta-coesao-baixo-acoplamento | sha256:00000000
"""Extrator de grafo separado do embedder (RN-10, RF-12).

Extração de entidades/relações é um passo explícito do app: o LLM só
sugere relações, este módulo valida cada tripla e devolve a evidência
completa — confiança, origem (documento/chunk) e versão do extrator —
pronta para virar ``metadata.triples`` + proveniência nos metadados.

Governança (RF-11/RN-02): o provedor do extrator é resolvido pelo
roteador do tenant; provedor local (Ollama) roda sem política, qualquer
outro é processamento externo e passa pela política corporativa
fail-closed **antes** de qualquer chamada de LLM.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from billing_byok.services.roteador import RoteadorLLM
from rag.agregador import normalizar_nome
from rag.extracao import extrair_entidades_do_chunk
from rag.schema import obter_schema
from rag.services.politica_modelos import decidir_envio, registrar_decisao

#: Confiança usada quando o LLM não devolve um número confiável.
CONFIANCA_PADRAO = 0.5
#: Entidade precisa ter nome de verdade (evita "a", "de", ruído do LLM).
TAMANHO_MINIMO_ENTIDADE = 2
#: Provedores que rodam na máquina do tenant: não é processamento externo.
PROVEDORES_LOCAIS = frozenset({"ollama"})


@dataclass(frozen=True)
class TriplaValidada:
    """Relação já validada, com evidência para auditoria (RN-10/RF-12)."""

    origem: str
    relacao: str
    destino: str
    confianca: float
    documento_id: str
    chunk_id: str
    extrator: str
    provedor: str

    @property
    def tupla(self) -> tuple[str, str, str]:
        """Formato aceito por ``metadata.triples`` (D-08)."""
        return (self.origem, self.relacao, self.destino)

    @property
    def metadados(self) -> dict[str, Any]:
        """Proveniência da tripla para os metadados da memória (RN-10)."""
        return {
            "documento_id": self.documento_id,
            "chunk_id": self.chunk_id,
            "confianca": self.confianca,
            "extrator": self.extrator,
            "provedor": self.provedor,
        }


def provedor_externo(provedor: str) -> str | None:
    """Devolve o slug externo do provedor; ``None`` quando é local.

    Mesma regra dos embeddings: só o provedor local dispensa a política
    corporativa — qualquer outro provedor de API recebe conteúdo e exige
    autorização prévia (RF-11).

    Args:
        provedor: slug resolvido pelo roteador do tenant.

    Returns:
        Slug normalizado ou ``None`` para provedor local.
    """
    slug = provedor.strip().lower()
    return None if slug in PROVEDORES_LOCAIS else slug


def validar_triplas(
    brutas: list[dict] | tuple[dict, ...],
    *,
    schema: dict | None,
    documento_id: Any,
    chunk_id: Any,
    extrator: Any,
    provedor: str,
    confianca_padrao: float = CONFIANCA_PADRAO,
) -> list[TriplaValidada]:
    """Valida relações brutas do LLM e anexa proveniência (RN-10).

    Regras: entidades não vazias com nome real, relação no schema
    (quando o schema tem tipos), sem auto-relação e confiança em ``[0, 1]``.
    Triplas repetidas colapsam mantendo a maior confiança e o texto da
    primeira ocorrência. Nenhuma tripla sai daqui sem documento, chunk e
    versão do extrator.

    Args:
        brutas: relações no formato ``{origem, destino, tipo, confianca}``.
        schema: schema ontológico vigente (chave ``tipos_relacionamento``).
        documento_id: documento de origem (obrigatório).
        chunk_id: chunk de origem (obrigatório).
        extrator: nome/versão do modelo que extraiu (obrigatório).
        provedor: slug do provedor resolvido (informativo, pode ser local).
        confianca_padrao: confiança quando o LLM não devolve número válido.

    Returns:
        Triplas validadas, em ordem determinística de primeira ocorrência.

    Raises:
        ValueError: proveniência obrigatória ausente (documento/chunk/extrator).
    """
    origem_doc = str(documento_id or "").strip()
    origem_chunk = str(chunk_id or "").strip()
    versao = str(extrator or "").strip()
    if not origem_doc or not origem_chunk or not versao:
        raise ValueError("Tripla sem proveniência obrigatória (documento_id, chunk_id e extrator)")

    tipos_relacionamento = {
        str(tipo).strip().upper() for tipo in ((schema or {}).get("tipos_relacionamento") or {})
    }
    padrao = _confianca(confianca_padrao, CONFIANCA_PADRAO)
    validas: dict[tuple[str, str, str], TriplaValidada] = {}

    for bruta in brutas:
        origem = str(bruta.get("origem") or "").strip()
        destino = str(bruta.get("destino") or "").strip()
        relacao = str(bruta.get("tipo") or "").strip().upper()
        if len(origem) < TAMANHO_MINIMO_ENTIDADE or len(destino) < TAMANHO_MINIMO_ENTIDADE:
            continue
        if not relacao:
            continue
        if normalizar_nome(origem) == normalizar_nome(destino):
            continue
        if tipos_relacionamento and relacao not in tipos_relacionamento:
            continue

        chave = (normalizar_nome(origem), relacao, normalizar_nome(destino))
        anterior = validas.get(chave)
        confianca = _confianca(bruta.get("confianca"), padrao)
        if anterior is None:
            validas[chave] = TriplaValidada(
                origem=origem,
                relacao=relacao,
                destino=destino,
                confianca=confianca,
                documento_id=origem_doc,
                chunk_id=origem_chunk,
                extrator=versao,
                provedor=provedor.strip(),
            )
        elif confianca > anterior.confianca:
            validas[chave] = replace(anterior, confianca=confianca)

    return list(validas.values())


def _confianca(valor: Any, padrao: float) -> float:
    """Normaliza a confiança para ``[0, 1]`` (ausência/ruído → padrão)."""
    if valor is None or isinstance(valor, bool):
        return padrao
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return padrao
    return min(1.0, max(0.0, numero))


class ExtratorGrafo:
    """Extrai triplas de um chunk como passo explícito do app (RN-10).

    O embedder continua fora do caminho: embeddings e extração têm
    provedores, decisões de política e evidências próprias.
    """

    def __init__(
        self,
        *,
        roteador: Any | None = None,
        extrair_llm: Callable[..., dict] | None = None,
    ) -> None:
        """Monta o extrator com dependências injetáveis (padrão: produção).

        Args:
            roteador: resolvedor de provedor/modelo do tenant
                (padrão: ``billing_byok.services.roteador.RoteadorLLM``).
            extrair_llm: função de extração por chunk (padrão:
                ``rag.extracao.extrair_entidades_do_chunk``).
        """
        self._roteador = RoteadorLLM() if roteador is None else roteador
        self._extrair_llm = extrair_entidades_do_chunk if extrair_llm is None else extrair_llm

    def resolver_modelo(self, tenant_id: Any) -> tuple[str, str]:
        """Resolve o provedor e o modelo do LLM de extração do tenant.

        Args:
            tenant_id: UUID do tenant dono da extração.

        Returns:
            Tupla ``(provedor, modelo)`` — a versão do extrator.
        """
        provedor, config = self._roteador.resolver_provedor(tenant_id)
        return str(provedor), str(self._roteador.plan_model(provedor, config))

    def extrair(
        self,
        tenant: Any,
        *,
        documento_id: Any,
        chunk_id: Any,
        texto: str,
        schema: dict | None = None,
    ) -> list[TriplaValidada]:
        """Extrai e valida as triplas de um único chunk.

        A política corporativa é decidida e auditada **antes** de qualquer
        chamada de LLM: provedor externo sem autorização nega sem rede
        (RF-11).

        Args:
            tenant: dono do conteúdo (``Tenant`` ou ``None``).
            documento_id: documento de origem do chunk.
            chunk_id: chunk de origem.
            texto: conteúdo do chunk.
            schema: schema ontológico; se ausente, usa o versionado.

        Returns:
            Triplas validadas com confiança, origem e versão do extrator.

        Raises:
            ProcessamentoExternoNegado: a política negou o envio.
        """
        tenant_id = getattr(tenant, "id", tenant)
        provedor, modelo = self.resolver_modelo(tenant_id)
        decisao = decidir_envio(
            tenant,
            modelo=modelo,
            provedor_externo=provedor_externo(provedor),
        )
        registrar_decisao(decisao, operacao="extracao")
        decisao.exigir_permitido()

        schema_efetivo = obter_schema() if schema is None else schema
        brutas = self._extrair_llm(tenant_id=tenant_id, texto=texto, schema=schema_efetivo)
        return validar_triplas(
            list(brutas.get("relacoes") or []),
            schema=schema_efetivo,
            documento_id=documento_id,
            chunk_id=chunk_id,
            extrator=modelo,
            provedor=provedor,
        )
