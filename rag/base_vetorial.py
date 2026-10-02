"""Base vetorial ChromaDB com escopo por camada (empresa/departamento/agente).

Cada chunk é armazenado com metadados de ``tenant_id``, ``escopo`` e, quando
aplicável, ``department_id`` e/ou ``agent_template_id``. Toda consulta filtra
por esses metadados, garantindo isolamento entre tenants (LGPD/multi-tenant).
"""

import logging
import uuid

import chromadb

from rag import config

logger = logging.getLogger(__name__)

_client = None
_colecao = None


def _condicao_escopo(*, tenant_id: str, tipo: str, **filtros) -> dict:
    """Monta a condição `$and` de uma camada de escopo no ChromaDB."""
    condicoes = [{"tenant_id": tenant_id}, {"escopo": tipo}]
    for chave, valor in filtros.items():
        if valor is not None:
            condicoes.append({chave: valor})
    return {"$and": condicoes}


def _filtro_escopo(tenant_id: str, department_id: str) -> dict:
    """Monta o filtro `where` do ChromaDB para a camada de departamento."""
    return _condicao_escopo(tenant_id=tenant_id, tipo="departamento", department_id=department_id)


def _filtro_escopos(*, tenant_id: str, camadas: list[dict]) -> dict:
    """Monta o filtro `where` em união de camadas (agente, depto, empresa).

    Args:
        tenant_id: UUID do tenant (filtro obrigatório em todas as camadas).
        camadas: lista de dicts descrevendo cada camada consultada:
            ``{"tipo": "empresa"}``,
            ``{"tipo": "departamento", "department_id": str}``,
            ``{"tipo": "agente", "agent_template_id": str}``.

    Returns:
        Dict com ``$or`` das condições de cada camada.
    """
    condicoes = []
    for camada in camadas:
        tipo = camada["tipo"]
        condicoes.append(
            _condicao_escopo(
                tenant_id=tenant_id,
                tipo=tipo,
                department_id=camada.get("department_id"),
                agent_template_id=camada.get("agent_template_id"),
            )
        )
    if not condicoes:
        return {"tenant_id": tenant_id}
    if len(condicoes) == 1:
        return condicoes[0]
    return {"$or": condicoes}


def _metadados_escopo(
    *,
    tenant_id: str,
    department_id: str | None,
    escopo: str,
    agent_template_id: str | None,
    source: str,
    document_name: str = "",
    titulo: str = "",
    autor: str = "",
    fonte: str = "",
    idioma: str = "",
    tags: str = "",
) -> dict:
    """Monta os metadados de um chunk com o escopo e dados do documento."""
    metadados = {
        "tenant_id": tenant_id,
        "escopo": escopo,
        "source": source,
        "document_name": document_name,
        "titulo": titulo,
        "autor": autor,
        "fonte": fonte,
        "idioma": idioma,
        "tags": tags,
    }
    if escopo in ("departamento", "agente") and department_id:
        metadados["department_id"] = department_id
    if escopo == "agente" and agent_template_id:
        metadados["agent_template_id"] = agent_template_id
    return metadados


def obter_cliente():
    """Retorna o cliente ChromaDB persistente (lazy singleton)."""
    global _client
    if _client is None:
        config.CHROMA_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(config.CHROMA_DB_PATH))
    return _client


def _tenant_por_id(tenant_id: str):
    """Resolve a instancia Tenant p/ embeddings com o modelo do tenant (T142).

    Args:
        tenant_id: UUID do tenant (string).

    Returns:
        Instancia de ``multi_tenant.Tenant`` ou None (fallback global).
    """
    from multi_tenant.models import Tenant

    return Tenant.objects.filter(id=tenant_id).first()


def obter_colecao():
    """Retorna a coleção vetorial principal (lazy singleton)."""
    global _colecao
    if _colecao is None:
        _colecao = obter_cliente().get_or_create_collection(
            name=config.COLECAO_VETORIAL,
            metadata={"hnsw:space": "cosine"},
        )
    return _colecao


def inserir_chunks(
    *,
    tenant_id: str,
    department_id: str | None = None,
    escopo: str = "departamento",
    agent_template_id: str | None = None,
    chunks: list[dict],
    tenant=None,
) -> list[str]:
    """Insere chunks na coleção vetorial com metadados de escopo.

    Args:
        tenant_id: UUID do tenant.
        department_id: UUID do departamento (camadas depto/agente).
        escopo: camada do chunk (``empresa``, ``departamento`` ou ``agente``).
        agent_template_id: UUID do agente (camada ``agente``).
        chunks: lista de dicts com ``texto``, ``chroma_id`` e
            ``source_reference``. Opcionalmente ``vetor`` pronto (pipeline
            T142); sem vetor, os embeddings são gerados aqui.
        tenant: instância ``Tenant`` para o modelo de embeddings (T142).

    Returns:
        Lista de IDs gerados no ChromaDB.
    """
    if not chunks:
        return []

    colecao = obter_colecao()
    ids = []
    documentos = []
    metadados = []
    for chunk in chunks:
        chroma_id = chunk.get("chroma_id") or str(uuid.uuid4())
        ids.append(chroma_id)
        documentos.append(chunk["texto"])
        metadados.append(
            _metadados_escopo(
                tenant_id=tenant_id,
                department_id=department_id,
                escopo=escopo,
                agent_template_id=agent_template_id,
                source=chunk.get("source_reference", ""),
                document_name=chunk.get("document_name", ""),
                titulo=chunk.get("titulo", ""),
                autor=chunk.get("autor", ""),
                fonte=chunk.get("fonte", ""),
                idioma=chunk.get("idioma", ""),
                tags=chunk.get("tags", ""),
            )
        )

    # Item 6: o upsert precisa dos embeddings EXPLICITAMENTE — sem eles o
    # Chroma aplica o próprio modelo (384 dims) e a busca com o modelo do
    # app (1024) falha. Usa o vetor pronto do pipeline quando existir.
    vetores = [chunk.get("vetor") for chunk in chunks]
    if any(vetor is None for vetor in vetores):
        from rag import embeddings

        vetores = embeddings.gerar_embeddings(documentos, tenant=tenant)

    colecao.upsert(ids=ids, documents=documentos, metadatas=metadados, embeddings=vetores)
    return ids


def _normalizar_resultados(resultado: dict, limite: int | None = None) -> list[dict]:
    """Converte a resposta bruta do ChromaDB em itens com score."""
    itens = []
    ids = resultado.get("ids", [[]])[0]
    documentos = resultado.get("documents", [[]])[0]
    metadados = resultado.get("metadatas", [[]])[0]
    distancias = resultado.get("distances", [[]])[0]

    for i, chroma_id in enumerate(ids):
        meta = metadados[i] or {}
        itens.append(
            {
                "chroma_id": chroma_id,
                "texto": documentos[i],
                "source": meta.get("source", ""),
                "escopo": meta.get("escopo", ""),
                "agent_template_id": meta.get("agent_template_id"),
                "score": 1.0 - distancias[i] if i < len(distancias) else 0.0,
            }
        )
    return itens[:limite] if limite else itens


def consultar_vetores(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
) -> list[dict]:
    """Busca os chunks mais similares dentro do escopo do departamento.

    Args:
        tenant_id: UUID do tenant (filtro obrigatório).
        department_id: UUID do departamento (filtro obrigatório).
        consulta: texto da pergunta.
        top_k: número de resultados.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source`` e ``score``.
    """
    if not consulta.strip():
        return []

    colecao = obter_colecao()
    from rag import embeddings

    # T142: embedding da consulta com o MESMO modelo do tenant que indexou
    vetor = embeddings.gerar_embedding(consulta, consulta=True, tenant=_tenant_por_id(tenant_id))

    resultado = colecao.query(
        query_embeddings=[vetor],
        n_results=top_k,
        where=_filtro_escopo(tenant_id, department_id),
    )
    return _normalizar_resultados(resultado)


def consultar_vetores_escopos(
    *,
    tenant_id: str,
    consulta: str,
    top_k: int = 20,
    camadas: list[dict] | None = None,
) -> list[dict]:
    """Busca chunks em união de camadas de escopo, com isolamento por tenant.

    Args:
        tenant_id: UUID do tenant (filtro obrigatório).
        consulta: texto da pergunta.
        top_k: número de resultados (por camada consultada).
        camadas: lista de camadas a consultar; padrão é a empresa inteira.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source``, ``escopo``
        e ``score``, sem duplicatas de ``chroma_id``.
    """
    if not consulta.strip():
        return []
    if not camadas:
        camadas = [{"tipo": "empresa"}]

    colecao = obter_colecao()
    from rag import embeddings

    # T142: embedding da consulta com o MESMO modelo do tenant que indexou
    vetor = embeddings.gerar_embedding(consulta, consulta=True, tenant=_tenant_por_id(tenant_id))

    resultado = colecao.query(
        query_embeddings=[vetor],
        n_results=max(top_k, len(camadas)),
        where=_filtro_escopos(tenant_id=tenant_id, camadas=camadas),
    )

    itens = _normalizar_resultados(resultado)
    vistos: set[str] = set()
    unicos = []
    for item in itens:
        if item["chroma_id"] in vistos:
            continue
        vistos.add(item["chroma_id"])
        unicos.append(item)
    return unicos[:top_k]


def apagar_por_departamento(*, tenant_id: str, department_id: str) -> int:
    """Remove chunks da camada de departamento (re-indexação limpa)."""
    return apagar_por_escopo(
        tenant_id=tenant_id, escopo="departamento", department_id=department_id
    )


def apagar_por_escopo(
    *,
    tenant_id: str,
    escopo: str,
    department_id: str | None = None,
    agent_template_id: str | None = None,
) -> int:
    """Remove chunks de uma camada de escopo (re-indexação limpa)."""
    colecao = obter_colecao()
    if escopo == "departamento":
        where = _filtro_escopo(tenant_id, department_id)
    else:
        where = _condicao_escopo(
            tenant_id=tenant_id,
            tipo=escopo,
            department_id=department_id,
            agent_template_id=agent_template_id,
        )
    resultado = colecao.get(
        where=where,
        include=[],
    )
    ids = resultado.get("ids", [])
    if ids:
        colecao.delete(ids=ids)
    return len(ids)


def listar_chunks_departamento(*, tenant_id: str, department_id: str) -> list[dict]:
    """Lista os chunks da camada de departamento (amostragem/schema).

    Args:
        tenant_id: UUID do tenant (filtro obrigatório).
        department_id: UUID do departamento.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto`` e ``source``.
    """
    colecao = obter_colecao()
    resultado = colecao.get(
        where=_filtro_escopo(tenant_id, department_id),
        include=["documents", "metadatas"],
    )
    ids = resultado.get("ids", [])
    documentos = resultado.get("documents") or []
    metadatas = resultado.get("metadatas") or []
    return [
        {
            "chroma_id": ids[i],
            "texto": documentos[i] or "",
            "source": (metadatas[i] or {}).get("source", ""),
        }
        for i in range(len(ids))
    ]
