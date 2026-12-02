# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos models do app RAG (escopo por departamento). | sha256:70505349
"""Testes dos models do app RAG (escopo por departamento)."""

import uuid

import pytest

from rag.models import RagChunk, RagDocumento, RagQueryLog


@pytest.mark.django_db
def test_rag_documento_escopo_departamento(usuario_tenant):
    """RagDocumento deve pertencer ao departamento informado."""
    department = usuario_tenant["department"]
    doc = RagDocumento.objects.create(
        department=department,
        document_name="politicas.pdf",
        status="INDEXED",
        chunk_total=3,
    )

    assert doc.department_id == department.id
    assert doc.document_name == "politicas.pdf"
    assert doc.status == "INDEXED"
    assert doc.chunk_total == 3


@pytest.mark.django_db
def test_rag_chunk_referencia_documento_e_chroma(usuario_tenant):
    """RagChunk liga documento, departamento e ID do ChromaDB."""
    department = usuario_tenant["department"]
    doc = RagDocumento.objects.create(
        department=department, document_name="manual.xlsx", status="INDEXED"
    )
    chroma_id = str(uuid.uuid4())
    chunk = RagChunk.objects.create(
        document=doc,
        department=department,
        chunk_index=0,
        content="conteúdo do chunk",
        chroma_id=chroma_id,
        source_reference="aba 1",
    )

    assert chunk.document_id == doc.id
    assert chunk.department_id == department.id
    assert chunk.chroma_id == chroma_id
    assert RagChunk.objects.count() == 1


@pytest.mark.django_db
def test_rag_query_log_auditoria(usuario_tenant):
    """RagQueryLog registra consulta, modo e duração."""
    department = usuario_tenant["department"]
    log = RagQueryLog.objects.create(
        department=department,
        query="qual a política de férias?",
        modo="hibrido",
        results_count=5,
        duration_ms=120,
        origem="teste",
    )

    assert log.modo == "hibrido"
    assert log.results_count == 5
    assert log.duration_ms == 120
    assert log.created_at is not None


@pytest.mark.django_db
def test_rag_documento_nao_pertence_a_outro_departamento(usuario_tenant):
    """Documentos não vazam para outros departamentos."""
    from multi_tenant.models import Department, Tenant

    outro_tenant = Tenant.objects.create(name="Outra Empresa")
    outro_dep = Department.objects.create(tenant=outro_tenant, name="RH")

    dept = usuario_tenant["department"]
    RagDocumento.objects.create(department=dept, document_name="politicas.pdf")

    docs_do_dep = RagDocumento.objects.filter(department=dept)
    docs_outro = RagDocumento.objects.filter(department=outro_dep)

    assert docs_do_dep.count() == 1
    assert docs_outro.count() == 0
