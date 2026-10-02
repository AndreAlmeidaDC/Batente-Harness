"""Base vetorial PostgreSQL com pgvector para produção.

Substitui ChromaDB por PostgreSQL com extensão pgvector para produção.
Mantém a mesma interface da base_vetorial.py (ChromaDB) para compatibilidade.

T141 — ambiente limpo indexa e busca documento:

- **Pacote**: requer ``psycopg[binary]>=3.2`` e ``pgvector>=0.5``
  (dependências principais do ``pyproject.toml``); DSN montado com
  ``psycopg.conninfo.make_conninfo`` (escapa senha/especiais em vez de
  interpolar f-string).
- **Conexão**: host/porta/banco/usuário/senha com prioridade
  ``POSTGRES_*`` explícitas > ``DATABASE_URL`` (se postgres) > defaults
  do Docker Compose; conexão preguiçosa com lock, ping e reconexão
  automática (app pode subir antes do Postgres num ambiente limpo).
- **Schema**: DDL (extensão ``vector``, tabela e índices) executado uma
  vez por processo com retry na falha — sem reexecutar por query.
"""

import logging
import os
import threading
import uuid
from urllib.parse import unquote, urlparse

import psycopg
from psycopg import conninfo
from pgvector.psycopg import register_vector

from rag import config
from rag.erros import BackendVetorialFalhou

logger = logging.getLogger(__name__)

# Conexão preguiçosa: lock fecha a corrida de duas threads criando conexões.
_pg_pool = None
_lock_conexao = threading.Lock()

# DDL uma vez por processo; falha na criação mantém a flag pendente (retry).
_schema_pronto = False
_lock_schema = threading.Lock()


def _parametros_conexao() -> dict:
    """Resolve os parâmetros de conexão com a prioridade documentada.

    Returns:
        Dicionário com ``host``, ``port``, ``dbname``, ``user`` e
        ``password`` (todos strings).
    """
    if os.getenv("POSTGRES_HOST"):
        return {
            "host": os.environ.get("POSTGRES_HOST"),
            "port": os.getenv("POSTGRES_PORT", "5432"),
            "dbname": os.getenv("POSTGRES_DB", "harness_base_pme"),
            "user": os.getenv("POSTGRES_USER", "harness"),
            "password": os.getenv("POSTGRES_PASSWORD", "harness"),
        }

    url = os.getenv("DATABASE_URL", "")
    if url.startswith(("postgres://", "postgresql://")):
        parsed = urlparse(url)
        return {
            "host": parsed.hostname or "localhost",
            "port": str(parsed.port or 5432),
            "dbname": (parsed.path or "/").lstrip("/"),
            "user": unquote(parsed.username or "harness"),
            "password": unquote(parsed.password or "harness"),
        }

    return {
        "host": "localhost",
        "port": "5432",
        "dbname": "harness_base_pme",
        "user": "harness",
        "password": "harness",
    }


def _conectar():
    """Abre a conexão com o Postgres e registra o tipo ``vector``.

    Raises:
        BackendVetorialFalhou: Postgres inacessível (a mensagem nunca
            contém a senha).
    """
    parametros = _parametros_conexao()
    try:
        conexao = psycopg.connect(
            conninfo.make_conninfo(**parametros),
            autocommit=True,
        )
        register_vector(conexao)
        return conexao
    except psycopg.Error as exc:
        logger.error(
            "Falha ao conectar no Postgres pgvector (host=%s): %s",
            parametros.get("host"),
            exc,
        )
        raise BackendVetorialFalhou(f"conexão recusada em {parametros.get('host')}: {exc}") from exc


def _fechar_conexao():
    """Fecha e descarta a conexão atual (usada antes de reconectar)."""
    global _pg_pool
    if _pg_pool is not None:
        try:
            _pg_pool.close()
        except psycopg.Error:  # conexão já morta; nada a fazer
            pass
    _pg_pool = None


def _get_pg_connection():
    """Retorna conexão PostgreSQL com pgvector registrado (T141).

    Conexão preguiçosa protegida por lock; faz ping e reconecta quando
    a conexão caiu (ambiente limpo pode subir o app antes do Postgres).

    Returns:
        Conexão ``psycopg`` viva em modo autocommit.

    Raises:
        BackendVetorialFalhou: Postgres inacessível.
    """
    global _pg_pool
    with _lock_conexao:
        if _pg_pool is not None and not _pg_pool.closed:
            try:
                _pg_pool.execute("SELECT 1")
                return _pg_pool
            except psycopg.Error as exc:
                logger.warning("Conexão pgvector obsoleta, reconectando: %s", exc)
                _fechar_conexao()
        _pg_pool = _conectar()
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

        # O id do Chroma é uma string; a chave primária é UUID. Guardamos o id
        # original em `chroma_id` e derivamos o UUID de forma determinística
        # (uuid5), para reindexar o mesmo chunk continuar fazendo upsert (T143).
        cur.execute("""
            ALTER TABLE rag_embeddings ADD COLUMN IF NOT EXISTS chroma_id TEXT;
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


# T143: allowlist de colunas dinamicas nos filtros (anti-injection) —
# so passamos placeholders %s; valores nunca entram interpolados.
_COLUNAS_FILTRO = frozenset({"department_id", "agent_template_id"})


def _uuid_de_chroma(tenant_id: str, chroma_id: str) -> str:
    """UUID determinístico para o id textual do Chroma (chave primária é UUID).

    O namespace inclui o tenant: o mesmo ``chroma_id`` em duas PMEs não colide.
    """
    import uuid

    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"rag:{tenant_id}:{chroma_id}"))


def _condicao_escopo(*, tenant_id: str, tipo: str, **filtros) -> tuple[str, list]:
    """Monta a condição WHERE parametrizada de uma camada de escopo (T143).

    Args:
        tenant_id: UUID do tenant (obrigatorio em toda linha).
        tipo: escopo (empresa/departamento/agente).
        filtros: colunas extras (allowlist: department_id, agent_template_id).

    Returns:
        Tupla ``(clausula, params)`` — use sempre ``cur.execute(sql, params)``.

    Raises:
        ValueError: coluna de filtro fora da allowlist.
    """
    clausulas = ["tenant_id = %s", "escopo = %s"]
    params: list = [tenant_id, tipo]
    for chave, valor in filtros.items():
        if chave not in _COLUNAS_FILTRO:
            raise ValueError(f"Coluna de filtro nao permitida: {chave}")
        if not valor:
            continue
        clausulas.append(f"{chave} = %s")
        params.append(valor)
    return " AND ".join(clausulas), params


def _filtro_escopo(tenant_id: str, department_id: str) -> tuple[str, list]:
    """Monta o filtro WHERE parametrizado da camada de departamento (T143).

    Returns:
        Tupla ``(clausula, params)``.
    """
    return _condicao_escopo(tenant_id=tenant_id, tipo="departamento", department_id=department_id)


def _filtro_escopos(*, tenant_id: str, camadas: list[dict]) -> tuple[str, list]:
    """Monta o filtro WHERE parametrizado em união de camadas (T143).

    Todas as camadas levam o ``tenant_id`` — isolamento por PME garantido
    estruturalmente (valor via placeholder, nunca interpolado).

    Returns:
        Tupla ``(clausula, params)``.
    """
    partes: list[str] = []
    params: list = []
    for camada in camadas:
        clausula, valores = _condicao_escopo(
            tenant_id=tenant_id,
            tipo=camada["tipo"],
            department_id=camada.get("department_id"),
            agent_template_id=camada.get("agent_template_id"),
        )
        partes.append(f"({clausula})")
        params.extend(valores)

    if not partes:
        return "tenant_id = %s", [tenant_id]
    return " OR ".join(partes), params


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
    """Garante que a tabela e índices existam (DDL uma vez por processo, T141).

    A primeira chamada executa o DDL; as seguintes são no-ops. Se o DDL
    falhar (Postgres ainda subindo, permissão), a flag fica pendente e a
    próxima chamada tenta de novo.

    Raises:
        BackendVetorialFalhou: DDL recusado pelo Postgres.
    """
    global _schema_pronto
    if _schema_pronto:
        return
    with _lock_schema:
        if _schema_pronto:
            return
        try:
            _ensure_table()
        except psycopg.Error as exc:
            raise BackendVetorialFalhou(f"falha ao criar schema: {exc}") from exc
        _schema_pronto = True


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


def _tenant_por_id(tenant_id: str):
    """Resolve a instancia Tenant para gerar embeddings com o modelo do tenant (T142).

    Args:
        tenant_id: UUID do tenant (string).

    Returns:
        Instancia de ``multi_tenant.Tenant`` ou None (fallback global).
    """
    from multi_tenant.models import Tenant

    return Tenant.objects.filter(id=tenant_id).first()


def inserir_chunks(
    *,
    tenant_id: str,
    department_id: str | None = None,
    escopo: str = "departamento",
    agent_template_id: str | None = None,
    chunks: list[dict],
    tenant=None,
) -> list[str]:
    """Insere chunks na tabela vetorial PostgreSQL com metadados de escopo.

    Cada chunk pode trazer ``"vetor"`` pronto (gerado em lote pelo pipeline
    com o modelo do tenant); sem vetor, e gerado aqui com o modelo do
    ``tenant`` informado (ou o global, se None) — T142.
    """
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

            vetor = chunk.get("vetor")
            if vetor is None:
                vetor = embeddings.gerar_embedding(chunk["texto"], tenant=tenant)
            embeddings._validar_dimensao([vetor])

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

            cur.execute(
                """
                INSERT INTO rag_embeddings 
                (id, chroma_id, tenant_id, department_id, escopo, agent_template_id,
                 texto, source, document_name, titulo, autor, fonte, idioma, tags, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    chroma_id = EXCLUDED.chroma_id,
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
            """,
                (
                    _uuid_de_chroma(tenant_id, chroma_id),
                    str(chroma_id),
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
                    vetor,
                ),
            )

    return ids


def _normalizar_resultados(resultado: list, limite: int | None = None) -> list[dict]:
    """Converte a resposta do PostgreSQL em itens com score."""
    itens = []
    for row in resultado:
        (
            chroma_id,
            tenant_id,
            department_id,
            escopo,
            agent_template_id,
            texto,
            source,
            document_name,
            titulo,
            autor,
            fonte,
            idioma,
            tags,
            embedding,
            score,
        ) = row

        itens.append(
            {
                "chroma_id": str(chroma_id),
                "texto": texto,
                "source": source or "",
                "escopo": escopo,
                "agent_template_id": str(agent_template_id) if agent_template_id else None,
                "score": float(score) if score else 0.0,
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
    """Busca os chunks mais similares dentro do escopo do departamento."""
    if not consulta.strip():
        return []

    from rag import embeddings

    # T142: embedding da consulta com o MESMO modelo do tenant que indexou
    vetor = embeddings.gerar_embedding(consulta, consulta=True, tenant=_tenant_por_id(tenant_id))

    _ensure_initialized()
    conn = _get_pg_connection()

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT chroma_id, tenant_id, department_id, escopo, agent_template_id,
                   texto, source, document_name, titulo, autor, fonte, idioma, tags,
                   embedding,
                   1 - (embedding <=> %s::vector) as score
            FROM rag_embeddings
            WHERE tenant_id = %s AND escopo = 'departamento' AND department_id = %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """,
            (vetor, tenant_id, department_id, vetor, top_k),
        )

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

    # T142: embedding da consulta com o MESMO modelo do tenant que indexou
    vetor = embeddings.gerar_embedding(consulta, consulta=True, tenant=_tenant_por_id(tenant_id))

    _ensure_initialized()
    conn = _get_pg_connection()

    where_clause, params_where = _filtro_escopos(tenant_id=tenant_id, camadas=camadas)

    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT chroma_id, tenant_id, department_id, escopo, agent_template_id,
                   texto, source, document_name, titulo, autor, fonte, idioma, tags,
                   embedding,
                   1 - (embedding <=> %s::vector) as score
            FROM rag_embeddings
            WHERE {where_clause}
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """,
            # O placeholder do score vem ANTES do WHERE na query (ordem posicional).
            (vetor, *params_where, vetor, top_k),
        )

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

    where, params = _condicao_escopo(
        tenant_id=tenant_id,
        tipo=escopo,
        department_id=department_id,
        agent_template_id=agent_template_id,
    )

    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM rag_embeddings WHERE {where} RETURNING id", params)
        deleted = cur.fetchall()
        return len(deleted)


def listar_chunks_departamento(*, tenant_id: str, department_id: str) -> list[dict]:
    """Lista os chunks da camada de departamento (amostragem/schema).

    Extração da consulta que antes vivia em ``rag.amostragem`` — o SQL é
    específico do pgvector e não pode vazar para os consumidores.

    Args:
        tenant_id: UUID do tenant (filtro obrigatório).
        department_id: UUID do departamento.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto`` e ``source``.
    """
    _ensure_initialized()
    conn = _get_pg_connection()
    where_clause, params = _filtro_escopo(tenant_id, department_id)
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT chroma_id, texto, source FROM rag_embeddings WHERE {where_clause}",
            params,
        )
        rows = cur.fetchall()
    return [
        {"chroma_id": str(chroma_id), "texto": texto, "source": source or ""}
        for chroma_id, texto, source in rows
    ]
