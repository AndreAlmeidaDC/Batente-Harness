"""Testes do RAG em camadas (empresa/departamento/agente) e da união de escopos.

Usa dublês para embeddings e ChromaDB efêmero; não depende do Neo4j.
"""

import pytest

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Department, Employee, Tenant
from rag.base_vetorial_pgvector import consultar_vetores_escopos, inserir_chunks
from rag.models import RagDocumento
from rag.recuperador import recuperar_chunks_agente


@pytest.fixture
def ambiente_vetorial(monkeypatch):
    """Cria tenant/departamento/agente e dublês de embeddings + ChromaDB."""
    from django.contrib.auth.models import User

    tenant = Tenant.objects.create(name="Empresa Camadas", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Comercial")
    outro = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="gestor_camadas", password="x")
    employee = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept, name="Atendente", tool_allowlist=["analise_sql"]
    )
    agente.rag_camadas = ["agente", "departamento", "empresa"]
    agente.save()

    import hashlib

    def fake_embedding(texto, *, consulta=False, tenant=None):
        digest = hashlib.sha256(texto.encode("utf-8")).digest()
        return [float(b) / 255.0 for b in digest[:8]]

    def fake_embeddings(textos, *, consulta=False, batch_size=32, tenant=None, **kwargs):
        return [fake_embedding(t, consulta=consulta, tenant=tenant) for t in textos]

    import rag.embeddings as mod_embeddings

    monkeypatch.setattr(mod_embeddings, "gerar_embedding", fake_embedding)
    monkeypatch.setattr(mod_embeddings, "gerar_embeddings", fake_embeddings)

    import rag.base_vetorial_pgvector as mod_bv
    import rag.embeddings as mod_emb
    from rag.base_vetorial_pgvector import _get_pg_connection

    monkeypatch.setattr(mod_bv, "obter_cliente", lambda: _get_pg_connection())
    monkeypatch.setattr(mod_bv, "obter_colecao", lambda: "rag_embeddings")
    monkeypatch.setattr(
        mod_emb, "gerar_embedding", lambda texto, *, consulta=False, tenant=None: [0.0] * 1024
    )
    monkeypatch.setattr(
        mod_emb, "gerar_embeddings", lambda textos, **kw: [[0.0] * 1024 for _ in textos]
    )

    return {"tenant": tenant, "dept": dept, "outro": outro, "employee": employee, "agente": agente}


@pytest.mark.django_db
def test_inserir_chunks_agente_grava_metadados_do_escopo(ambiente_vetorial):
    """Chunks da camada agente gravam agent_template_id/escopo nos metadados."""
    from rag.base_vetorial_pgvector import _get_pg_connection

    ag = ambiente_vetorial["agente"]
    dept = ambiente_vetorial["dept"]

    inserir_chunks(
        tenant_id=str(ag.department.tenant_id),
        department_id=str(dept.id),
        escopo="agente",
        agent_template_id=str(ag.id),
        chunks=[{"texto": "regra do agente", "chroma_id": "00000000-0000-0000-0000-000000000005"}],
    )

    conn = _get_pg_connection()
    with conn.cursor() as cur:
        # A chave primária é UUID derivado do chroma_id (T143); a coluna
        # `chroma_id` guarda o id original do Chroma.
        cur.execute(
            "SELECT escopo, agent_template_id, tenant_id FROM rag_embeddings "
            "WHERE chroma_id = %s AND tenant_id = %s",
            ("00000000-0000-0000-0000-000000000005", str(ag.department.tenant_id)),
        )
        row = cur.fetchone()
        assert row is not None
        assert row[0] == "agente"
        assert str(row[1]) == str(ag.id)
        assert str(row[2]) == str(ag.department.tenant_id)


@pytest.mark.django_db
def test_union_retorna_camadas_empresa_departamento_e_agente(ambiente_vetorial):
    """A consulta em união retorna chunks das três camadas do mesmo tenant."""
    ctx = ambiente_vetorial
    tenant, dept, ag = ctx["tenant"], ctx["dept"], ctx["agente"]
    tid = str(tenant.id)
    did = str(dept.id)
    aid = str(ag.id)

    inserir_chunks(
        tenant_id=tid,
        escopo="empresa",
        chunks=[
            {
                "texto": "política geral da empresa",
                "chroma_id": "00000000-0000-0000-0000-000000000001",
            }
        ],
    )
    inserir_chunks(
        tenant_id=tid,
        department_id=did,
        escopo="departamento",
        chunks=[
            {"texto": "playbook comercial", "chroma_id": "00000000-0000-0000-0000-000000000002"}
        ],
    )
    inserir_chunks(
        tenant_id=tid,
        department_id=did,
        escopo="agente",
        agent_template_id=aid,
        chunks=[
            {
                "texto": "tom de voz do atendente",
                "chroma_id": "00000000-0000-0000-0000-000000000003",
            }
        ],
    )

    resultado = consultar_vetores_escopos(
        tenant_id=tid,
        consulta="política e playbook e tom",
        top_k=10,
        camadas=[
            {"tipo": "empresa"},
            {"tipo": "departamento", "department_id": did},
            {"tipo": "agente", "agent_template_id": aid},
        ],
    )

    ids = {r["chroma_id"] for r in resultado}
    assert ids == {
        "00000000-0000-0000-0000-000000000001",
        "00000000-0000-0000-0000-000000000002",
        "00000000-0000-0000-0000-000000000003",
    }


@pytest.mark.django_db
def test_union_isola_outro_tenant(ambiente_vetorial):
    """A união de escopos não vaza conhecimento de outro tenant."""
    ctx = ambiente_vetorial
    tenant, dept, ag = ctx["tenant"], ctx["dept"], ctx["agente"]
    outro_tenant = Tenant.objects.create(name="Concorrente")
    outro_dept = Department.objects.create(tenant=outro_tenant, name="Ops")

    inserir_chunks(
        tenant_id=str(tenant.id),
        department_id=str(dept.id),
        chunks=[
            {"texto": "dado interno sigiloso", "chroma_id": "00000000-0000-0000-0000-000000000004"}
        ],
    )

    resultado = consultar_vetores_escopos(
        tenant_id=str(outro_tenant.id),
        consulta="dado interno",
        top_k=10,
        camadas=[{"tipo": "departamento", "department_id": str(outro_dept.id)}],
    )
    assert resultado == []


@pytest.mark.django_db
def test_recuperar_chunks_agente_respeita_camadas(ambiente_vetorial):
    """Camadas selecionadas no agente filtram a recuperação."""
    ctx = ambiente_vetorial
    tenant, dept, ag = ctx["tenant"], ctx["dept"], ctx["agente"]
    tid, did, aid = str(tenant.id), str(dept.id), str(ag.id)

    inserir_chunks(
        tenant_id=tid,
        escopo="empresa",
        chunks=[
            {
                "texto": "política geral da empresa",
                "chroma_id": "00000000-0000-0000-0000-000000000001",
            }
        ],
    )
    inserir_chunks(
        tenant_id=tid,
        department_id=did,
        escopo="agente",
        agent_template_id=aid,
        chunks=[
            {
                "texto": "conhecimento do atendente",
                "chroma_id": "00000000-0000-0000-0000-000000000002",
            }
        ],
    )

    ag.rag_camadas = ["agente"]
    ag.save()

    resultado = recuperar_chunks_agente(ag, consulta="conhecimento", top_k=10, threshold=0.0)
    ids = {r["chroma_id"] for r in resultado}
    assert ids == {"00000000-0000-0000-0000-000000000002"}

    resultado_todas = recuperar_chunks_agente(
        ag,
        consulta="missao e conhecimento",
        top_k=10,
        camadas=["agente", "empresa"],
        threshold=0.0,
    )
    assert {r["chroma_id"] for r in resultado_todas} == {
        "00000000-0000-0000-0000-000000000001",
        "00000000-0000-0000-0000-000000000002",
    }


@pytest.mark.django_db
def test_pipeline_indexa_documento_na_camada_agente(ambiente_vetorial, monkeypatch):
    """`indexar_documento` grava RagDocumento/RagChunk com escopo e agente."""
    import rag.pipeline as mod_pipeline

    monkeypatch.setattr(
        "rag.pipeline.leitura.ler_arquivo", lambda caminho: "texto do manual de atendimento" * 20
    )
    monkeypatch.setattr(mod_pipeline, "amostrar_chunks", lambda *a, **k: [])
    monkeypatch.setattr(mod_pipeline, "indexar_snapshot_no_grafo", lambda *a, **k: None)

    ctx = ambiente_vetorial
    doc = mod_pipeline.indexar_documento(
        ctx["dept"],
        "manual.pdf",
        escopo="agente",
        agent_template=ctx["agente"],
    )

    doc_db = RagDocumento.objects.get(pk=doc.pk)
    assert doc_db.escopo == "agente"
    assert doc_db.agent_template_id == ctx["agente"].id
    assert doc_db.department_id == ctx["dept"].id
    assert doc_db.status == "INDEXED"
    assert doc_db.rag_chunks.filter(escopo="agente").count() == doc_db.chunk_total
    assert (
        doc_db.rag_chunks.filter(agent_template_id=ctx["agente"].id).count() == doc_db.chunk_total
    )


@pytest.mark.django_db
def test_pipeline_indexa_documento_na_camada_empresa(ambiente_vetorial, monkeypatch):
    """Escopo empresa grava tenant no documento e não exige departamento."""
    import rag.pipeline as mod_pipeline

    monkeypatch.setattr(
        "rag.pipeline.leitura.ler_arquivo", lambda caminho: "política corporativa" * 15
    )
    monkeypatch.setattr(mod_pipeline, "amostrar_chunks", lambda *a, **k: [])
    monkeypatch.setattr(mod_pipeline, "indexar_snapshot_no_grafo", lambda *a, **k: None)

    ctx = ambiente_vetorial
    doc = mod_pipeline.indexar_documento(ctx["dept"], "politica.docx", escopo="empresa")

    doc_db = RagDocumento.objects.get(pk=doc.pk)
    assert doc_db.escopo == "empresa"
    assert doc_db.tenant_id == ctx["tenant"].id
    assert doc_db.department_id is None
    assert doc_db.rag_chunks.filter(escopo="empresa").count() == doc_db.chunk_total


@pytest.mark.django_db
def test_grafo_indisponivel_documento_fica_indexed(ambiente_vetorial, monkeypatch, caplog):
    """Item 8: falha na etapa do grafo nao derruba a indexacao (INDEXED + aviso).

    Vetores ja gravados + LLM/Cypher do grafo indisponivel: o documento
    termina INDEXED com aviso 'grafo nao indexado', nunca FAILED.
    """
    import logging

    import rag.pipeline as mod_pipeline
    from rag.models import TenantRagConfig

    monkeypatch.setattr("rag.pipeline.leitura.ler_arquivo", lambda caminho: "texto do manual" * 20)

    def _grafu_explode(*args, **kwargs):
        raise RuntimeError("LLM de extracao indisponivel")

    monkeypatch.setattr(mod_pipeline, "amostrar_chunks", _grafu_explode)

    ctx = ambiente_vetorial
    TenantRagConfig.objects.create(
        tenant=ctx["tenant"],
        modelo_embeddings="intfloat/multilingual-e5-large",
        neo4j_habilitado=True,
    )

    with caplog.at_level(logging.WARNING):
        doc = mod_pipeline.indexar_documento(ctx["dept"], "manual.pdf")

    doc_db = RagDocumento.objects.get(pk=doc.pk)
    assert doc_db.status == "INDEXED"
    assert not doc_db.erro
    assert "grafo nao indexado" in caplog.text.lower()
