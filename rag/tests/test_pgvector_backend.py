"""Tests for RAG with PostgreSQL pgvector backend."""

import pytest
import uuid
from unittest.mock import MagicMock, patch


# Teste para verificar a dimensão do embedding
def test_embedding_dimension_1024():
    """Verifica se o modelo de embedding gera 1024 dimensões."""
    from rag.embeddings import gerar_embedding

    # Usar o modelo configurado (intfloat/multilingual-e5-large = 1024 dims)
    embedding = gerar_embedding("teste de embedding", consulta=True)

    # Verificar que o embedding tem 1024 dimensões
    assert len(embedding) == 1024, f"Esperado 1024 dimensões, obtido {len(embedding)}"


# Teste para verificar se o modelo atual é o intfloat/multilingual-e5-large
def test_modelo_embedding_atual():
    """Verifica se o modelo atual é intfloat/multilingual-e5-large."""
    from rag.config import MODELO_EMBEDDINGS

    assert MODELO_EMBEDDINGS == "intfloat/multilingual-e5-large"


# Testes para o backend pgvector
@pytest.mark.django_db
class TestPgVectorBackend:
    """Testes para o backend PostgreSQL pgvector."""

    def test_pgvector_connection(self):
        """Testa conexão com PostgreSQL e pgvector."""
        from rag.base_vetorial_pgvector import obter_cliente, obter_colecao

        cliente = obter_cliente()
        assert cliente is not None

        colecao = obter_colecao()
        assert colecao == "rag_embeddings"

    def test_pgvector_table_creation(self):
        """Testa criação da tabela e índices."""
        from rag.base_vetorial_pgvector import obter_cliente

        conn = obter_cliente()
        with conn.cursor() as cur:
            # Verificar se a tabela existe
            cur.execute("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'rag_embeddings'
                ORDER BY ordinal_position
            """)
            columns = cur.fetchall()

            column_names = [col[0] for col in columns]
            expected_columns = [
                "id",
                "tenant_id",
                "department_id",
                "escopo",
                "agent_template_id",
                "texto",
                "source",
                "document_name",
                "titulo",
                "autor",
                "fonte",
                "idioma",
                "tags",
                "embedding",
                "created_at",
            ]
            for col in expected_columns:
                assert col in column_names, f"Coluna {col} não encontrada"

    def test_pgvector_indexes(self):
        """Testa se os índices foram criados."""
        from rag.base_vetorial_pgvector import obter_cliente

        conn = obter_cliente()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT indexname 
                FROM pg_indexes 
                WHERE tablename = 'rag_embeddings'
            """)
            indexes = [row[0] for row in cur.fetchall()]

            expected_indexes = [
                "idx_rag_embeddings_tenant",
                "idx_rag_embeddings_department",
                "idx_rag_embeddings_escopo",
                "idx_rag_embeddings_agent",
                "idx_rag_embeddings_embedding",
            ]
            for idx in expected_indexes:
                assert idx in indexes, f"Índice {idx} não encontrado"

    def test_inserir_e_consultar_chunks(self):
        """Testa inserção e consulta de chunks."""
        from rag.base_vetorial_pgvector import inserir_chunks, consultar_vetores, apagar_por_escopo

        tenant_id = str(uuid.uuid4())
        department_id = str(uuid.uuid4())

        # Limpar antes do teste
        apagar_por_escopo(tenant_id=tenant_id, escopo="departamento", department_id=department_id)

        # Inserir chunks
        chunks = [
            {
                "texto": "Este é um documento de teste para o RAG",
                "source_reference": "teste.txt",
                "document_name": "teste.txt",
                "titulo": "Documento de Teste",
            }
        ]

        ids = inserir_chunks(
            tenant_id=tenant_id, department_id=department_id, escopo="departamento", chunks=chunks
        )

        assert len(ids) == 1
        assert len(ids[0]) == 36  # UUID

        # Consultar
        resultados = consultar_vetores(
            tenant_id=tenant_id, department_id=department_id, consulta="documento de teste", top_k=5
        )

        assert len(resultados) >= 1
        assert "RAG" in resultados[0]["texto"] or "teste" in resultados[0]["texto"].lower()
        assert resultados[0]["score"] > 0.5  # Alta similaridade

        # Limpar
        apagar_por_escopo(tenant_id=tenant_id, escopo="departamento", department_id=department_id)

    def test_consultar_vetores_escopos(self):
        """Testa consulta em múltiplos escopos."""
        from rag.base_vetorial_pgvector import (
            inserir_chunks,
            consultar_vetores_escopos,
            apagar_por_escopo,
        )

        tenant_id = str(uuid.uuid4())
        department_id = str(uuid.uuid4())

        apagar_por_escopo(tenant_id=tenant_id, escopo="departamento", department_id=department_id)
        apagar_por_escopo(tenant_id=tenant_id, escopo="empresa")

        # Inserir em diferentes escopos
        chunks_depto = [
            {
                "texto": "Documento do departamento",
                "source_reference": "depto.txt",
            }
        ]
        chunks_empresa = [
            {
                "texto": "Documento da empresa",
                "source_reference": "empresa.txt",
            }
        ]

        inserir_chunks(
            tenant_id=tenant_id,
            department_id=department_id,
            escopo="departamento",
            chunks=chunks_depto,
        )
        inserir_chunks(tenant_id=tenant_id, escopo="empresa", chunks=chunks_empresa)

        # Consultar ambos os escopos
        resultados = consultar_vetores_escopos(
            tenant_id=tenant_id,
            consulta="documento",
            camadas=[{"tipo": "departamento", "department_id": department_id}, {"tipo": "empresa"}],
            top_k=10,
        )

        assert len(resultados) >= 2

        # Limpar
        apagar_por_escopo(tenant_id=tenant_id, escopo="departamento", department_id=department_id)
        apagar_por_escopo(tenant_id=tenant_id, escopo="empresa")
