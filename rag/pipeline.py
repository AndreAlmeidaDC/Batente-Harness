"""Pipeline de indexação do app RAG.

Orquestra a ingestão completa de um documento: leitura → chunks →
embeddings → base vetorial → amostragem → schema → extração → agregação
→ grafo Neo4j. Cada etapa é rastreável por RagDocumento/RagChunk.
"""

import logging
import uuid

from django.utils import timezone

from rag import chunks as modulo_chunks
from rag import embeddings
from rag import leitura
from rag.agregador import agregar_snapshot
from rag.amostragem import amostrar_chunks
from rag.base_vetorial import apagar_por_departamento, apagar_por_escopo, inserir_chunks
from rag.extracao import extrair_entidades_do_chunk
from rag.indexacao_grafo import indexar_snapshot_no_grafo
from rag.models import RagChunk, RagDocumento
from rag.schema import obter_schema

logger = logging.getLogger(__name__)

ESCOPOS_VALIDOS = ("empresa", "departamento", "agente")


def indexar_documento(
    department,
    caminho: str,
    *,
    tamanho: int = 800,
    overlap: int = 80,
    escopo: str = "departamento",
    agent_template=None,
) -> RagDocumento:
    """Indexa um documento na camada de escopo informada.

    Args:
        department: instância de `multi_tenant.Department` (define o tenant).
        caminho: caminho do arquivo a indexar.
        tamanho: tamanho do chunk.
        overlap: overlap do chunk.
        escopo: camada de indexação (``empresa``, ``departamento`` ou
            ``agente``).
        agent_template: instância de `agente_runtime.AgentTemplate` (camada
            ``agente``).

    Returns:
        RagDocumento criado/atualizado.
    """
    if escopo not in ESCOPOS_VALIDOS:
        raise ValueError(f"Escopo inválido: {escopo}")
    if escopo == "agente" and agent_template is None:
        raise ValueError("Escopo 'agente' exige o parâmetro agent_template.")

    tenant = department.tenant
    documento = RagDocumento.objects.create(
        tenant=tenant if escopo == "empresa" else None,
        department=department if escopo != "empresa" else None,
        agent_template=agent_template if escopo == "agente" else None,
        escopo=escopo,
        document_name=caminho.split("\\")[-1].split("/")[-1],
        status="PENDING",
    )

    try:
        texto = leitura.ler_arquivo(caminho)
        fatias = modulo_chunks.fatiar_texto(texto, tamanho=tamanho, overlap=overlap)
        documentos = [f.texto for f in fatias]

        # Escopo do tenant/departamento/agente
        tenant_id = str(tenant.id)
        department_id = str(department.id)
        agent_template_id = str(agent_template.id) if agent_template else None

        # Re-indexação limpa: apaga apenas o índice da camada correspondente.
        apagar_por_escopo(
            tenant_id=tenant_id,
            escopo=escopo,
            department_id=department_id,
            agent_template_id=agent_template_id,
        )

        vetores = embeddings.gerar_embeddings(documentos)
        chunks_db = []
        for fatia, vetor in zip(fatias, vetores, strict=False):
            chroma_id = str(uuid.uuid4())
            chunks_db.append(
                {
                    "texto": fatia.texto,
                    "chroma_id": chroma_id,
                    "source_reference": fatia.origem,
                }
            )
            RagChunk.objects.create(
                document=documento,
                escopo=escopo,
                tenant=tenant if escopo == "empresa" else None,
                department=department if escopo != "empresa" else None,
                agent_template=agent_template if escopo == "agente" else None,
                chunk_index=fatia.indice,
                content=fatia.texto,
                chroma_id=chroma_id,
                source_reference=fatia.origem,
            )

        inserir_chunks(
            tenant_id=tenant_id,
            department_id=department_id,
            escopo=escopo,
            agent_template_id=agent_template_id,
            chunks=chunks_db,
        )

        # Grafo: amostragem → schema → extração → agregação → Neo4j
        amostras = amostrar_chunks(tenant_id=tenant_id, department_id=department_id)
        schema = obter_schema()
        if not schema.get("tipos_entidade") and amostras:
            from rag.schema import construir_schema

            construir_schema(tenant_id=tenant_id, department_id=department_id, amostras=amostras)
            schema = obter_schema()

        extracoes = []
        for amostra in amostras[:10]:
            extracoes.append(
                extrair_entidades_do_chunk(
                    tenant_id=tenant_id, texto=amostra["texto"], schema=schema
                )
            )

        snapshot = agregar_snapshot(extracoes)
        indexar_snapshot_no_grafo(
            snapshot, tenant_id=tenant_id, department_id=department_id
        )

        documento.status = "INDEXED"
        documento.chunk_total = len(chunks_db)
        documento.save(update_fields=["status", "chunk_total"])
        return documento

    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao indexar documento %s", caminho)
        documento.status = "FAILED"
        documento.erro = str(exc)
        documento.save(update_fields=["status", "erro"])
        raise