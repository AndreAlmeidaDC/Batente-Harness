"""Base vetorial PostgreSQL com pgvector para produção.

Substitui ChromaDB por PostgreSQL com extensão pgvector para produção.
Mantém a mesma interface da base_vetorial.py (ChromaDB) para compatibilidade.
"""

import logging
import uuid
import os
from typing import Optional

import psycopg
from pgvector.psycopg import register_vector

from rag import config

logger = logging.getLogger(__name__)

# Pool de conexões global
_pg_pool = None


def _get_pg_connection():
    """Retorna conexão PostgreSQL com pgvector registrado.
    
    Usa variáveis de ambiente para conexão (compatível com Docker).
    """
    global _pg_pool
    if _pg_pool is None:
        # Usar variáveis de ambiente ou defaults do Docker Compose
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        dbname = os.getenv("POSTGRES_DB", "harness_base_pme")
        user = os.getenv("POSTGRES_USER", "harness")
        password = os.getenv("POSTGRES_PASSWORD", "harness")
        
        dsn = f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
        _pg_pool = psycopg.connect(dsn, autocommit=True)
        register_vector(_pg_pool)
    return _pg_pool


def _ensure_table():
    """Cria a tabela de embeddings se não existir."""
    conn = _get_pg_connection()
    with conn.cursor() as cur:
        # Habilitar extensão pgvector se não existir
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Criar tabela de embeddings
        cur.execute("""
            CREATE TABLE IF NOT EXISTS rag_embeddings (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                tenant_id UUID NOT NULL,
                department_id UUID,
                escopo VARCHAR(50) NOT NULL,
                agent_template_id UUID,
                texto TEXT NOT NULL,
                source TEXT,
                document_name TEXT,
                titulo TEXT,
                autor TEXT,
                fonte TEXT,
                idioma TEXT,
                tags TEXT,
                embedding vector(1024),
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            );
        """)
        
        # Criar índices para performance
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_rag_embeddings_tenant 
            ON rag_embeddings (tenant_id);
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_rag_embeddings_department 
            ON rag_embeddings (department_id);
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_rag_embeddings_escopo 
            ON rag_embeddings (escopo);
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_rag_embeddings_agent 
            ON rag_embeddings (agent_template_id);
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_rag_embeddings_embedding 
            ON rag_embeddings USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64);
        """)
        
        logger.info("Tabela rag_embeddings e índices criados/verificados")


def _condicao_escopo(*, tenant_id: str, tipo: str, **filtros) -> str:
    """Monta a condição WHERE para uma camada de escopo no PostgreSQL."""
    condicoes = [f"tenant_id = '{tenant_id}'", f"escopo = '{tipo}'"]
    for chave, valor in filtros.items():
        if valor is not None:
            condicoes.append(f"{chave} = '{valor}'")
    return " AND ".join(condicoes)


def _filtro_escopo(tenant_id: str, department_id: str) -> str:
    """Monta o filtro WHERE para a camada de departamento no PostgreSQL."""
    return f"tenant_id = '{tenant_id}' AND escopo = 'departamento' AND department_id = '{department_id}'"


def _filtro_escopos(*, tenant_id: str, camadas: list[dict]) -> str:
    """Monta o filtro WHERE em união de camadas no PostgreSQL."""
    condicoes_or = []
    for camada in camadas:
        tipo = camada["tipo"]
        condicoes = [f"tenant_id = '{tenant_id}'", f"escopo = '{tipo}'"]
        if camada.get("department_id"):
            condicoes.append(f"department_id = '{camada['department_id']}'")
        if camada.get("agent_template_id"):
            condicoes.append(f"agent_template_id = '{camada['agent_template_id']}'")
        condicoes_or.append(" AND ".join(condicoes))
    
    if not condicoes_or:
        return f"tenant_id = '{tenant_id}'"
    if len(condicoes_or) == 1:
        return condicoes_or[0]
    return " OR ".join([f"({c})" for c in condicoes_or])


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


def _ensure_initialized():
    """Garante que a tabela e índices existam."""
    _ensure_table()


def _get_connection():
    """Retorna conexão PostgreSQL (para uso em context managers)."""
    return _get_pg_connection()


# --- API Pública (compatível com base_vetorial.py) ---

def obter_cliente():
    """Retorna o cliente PostgreSQL (compatibilidade com API ChromaDB)."""
    _ensure_initialized()
    return _get_pg_connection()


def obter_colecao():
    """Retorna a coleção vetorial (compatibilidade com API ChromaDB).
    
    No PostgreSQL, a 'coleção' é a tabela rag_embeddings.
    """
    _ensure_initialized()
    return "rag_embeddings"


def inserir_chunks(
    *,
    tenant_id: str,
    department_id: str | None = None,
    escopo: str = "departamento",
    agent_template_id: str | None = None,
    chunks: list[dict],
) -> list[str]:
    """Insere chunks na tabela vetorial PostgreSQL com metadados de escopo."""
    if not chunks:
        return []

    _ensure_initialized()
    conn = _get_pg_connection()
    ids = []
    
    with conn.cursor() as cur:
        for chunk in chunks:
            chroma_id = chunk.get("chroma_id") or str(uuid.uuid4())
            ids.append(chroma_id)
            
            from rag import embeddings
            vetor = embeddings.gerar_embedding(chunk["texto"])
            
            metadados = _metadados_escopo(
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
            
            cur.execute("""
                INSERT INTO rag_embeddings 
                (id, tenant_id, department_id, escopo, agent_template_id, 
                 texto, source, document_name, titulo, autor, fonte, idioma, tags, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    tenant_id = EXCLUDED.tenant_id,
                    department_id = EXCLUDED.department_id,
                    escopo = EXCLUDED.escopo,
                    agent_template_id = EXCLUDED.agent_template_id,
                    texto = EXCLUDED.texto,
                    source = EXCLUDED.source,
                    document_name = EXCLUDED.document_name,
                    titulo = EXCLUDED.titulo,
                    autor = EXCLUDED.autor,
                    fonte = EXCLUDED.fonte,
                    idioma = EXCLUDED.idioma,
                    tags = EXCLUDED.tags,
                    embedding = EXCLUDED.embedding
            """, (
                chroma_id,
                tenant_id,
                department_id,
                escopo,
                agent_template_id,
                chunk["texto"],
                metadados.get("source", ""),
                metadados.get("document_name", ""),
                metadados.get("titulo", ""),
                metadados.get("autor", ""),
                metadados.get("fonte", ""),
                metadados.get("idioma", ""),
                metadados.get("tags", ""),
                vetor
            ))
    
    return ids


def _normalizar_resultados(resultado: list, limite: int | None = None) -> list[dict]:
    """Converte a resposta do PostgreSQL em itens com score."""
    itens = []
    for row in resultado:
        chroma_id, tenant_id, department_id, escopo, agent_template_id, \
        texto, source, document_name, titulo, autor, fonte, idioma, tags, embedding, score = row
        
        itens.append({
            "chroma_id": str(chroma_id),
            "texto": texto,
            "source": source or "",
            "escopo": escopo,
            "agent_template_id": str(agent_template_id) if agent_template_id else None,
            "score": float(score) if score else 0.0,
        })
    
    return itens[:limite] if limite else itens


def consultar_vetores(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
) -> list[dict]:
    """Busca os chunks mais similares dentro do escopo do departamento."""
    if not consulta.strip():
        return []

    from rag import embeddings
    vetor = embeddings.gerar_embedding(consulta, consulta=True)
    
    _ensure_initialized()
    conn = _get_pg_connection()
    
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, tenant_id, department_id, escopo, agent_template_id,
                   texto, source, document_name, titulo, autor, fonte, idioma, tags,
                   embedding,
                   1 - (embedding <=> %s::vector) as score
            FROM rag_embeddings
            WHERE tenant_id = %s AND escopo = 'departamento' AND department_id = %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """, (vetor, tenant_id, department_id, vetor, top_k))
        
        resultados = cur.fetchall()
        return _normalizar_resultados(resultados, limite=top_k)


def consultar_vetores_escopos(
    *,
    tenant_id: str,
    consulta: str,
    top_k: int = 20,
    camadas: list[dict] | None = None,
) -> list[dict]:
    """Busca chunks em união de camadas de escopo, com isolamento por tenant."""
    if not consulta.strip():
        return []
    if not camadas:
        camadas = [{"tipo": "empresa"}]

    from rag import embeddings
    vetor = embeddings.gerar_embedding(consulta, consulta=True)
    
    _ensure_initialized()
    conn = _get_pg_connection()
    
    where_clause = _filtro_escopos(tenant_id=tenant_id, camadas=camadas)
    
    with _get_pg_connection().cursor() as cur:
        cur.execute(f"""
            SELECT id, tenant_id, department_id, escopo, agent_template_id,
                   texto, source, document_name, titulo, autor, fonte, idioma, tags,
                   embedding,
                   1 - (embedding <=> %s::vector) as score
            FROM rag_embeddings
            WHERE {where_clause}
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """, (vetor, vetor, top_k))
        
        resultados = cur.fetchall()
        itens = _normalizar_resultados(resultados, limite=top_k)
        
        # Remover duplicatas por chroma_id
        vistos = set()
        unicos = []
        for item in itens:
            if item["chroma_id"] in vistos:
                continue
            vistos.add(item["chroma_id"])
            unicos.append(item)
    
    return unicos[:top_k]


def apagar_por_departamento(*, tenant_id: str, department_id: str) -> int:
    """Remove chunks da camada de departamento."""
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
    """Remove chunks de uma camada de escopo."""
    _ensure_initialized()
    conn = _get_pg_connection()
    
    where = _condicao_escopo(
        tenant_id=tenant_id,
        tipo=escopo,
        department_id=department_id,
        agent_template_id=agent_template_id
    )
    
    with _get_pg_connection().cursor() as cur:
        cur.execute(f"DELETE FROM rag_embeddings WHERE {where} RETURNING id")
        deleted = cur.fetchall()
        return len(deleted)