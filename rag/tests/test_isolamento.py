"""Testes de isolamento cross-department na recuperação (vetor e grafo).

Não dependem do modelo de embeddings: usam dublê que retorna vetores
fictícios. Verificam que o filtro por tenant/departamento é aplicado na
camada de consulta vetorial.
"""

import pytest

from multi_tenant.models import Department, Tenant
from rag.base_vetorial import inserir_chunks
from rag.recuperador import recuperar_chunks


@pytest.fixture
def vetor_ficticio(monkeypatch):
    """Substitui a geração de embeddings por vetores determinísticos."""
    import rag.embeddings as mod_embeddings

    def fake_embedding(texto, *, consulta=False, tenant=None):
        # Vetor estável por hash do texto — sem download de modelo.
        import hashlib

        digest = hashlib.sha256(texto.encode("utf-8")).digest()
        return [float(b) / 255.0 for b in digest[:8]]

    def fake_embeddings(textos, *, consulta=False, batch_size=32, tenant=None):
        return [fake_embedding(t, consulta=consulta, tenant=tenant) for t in textos]

    monkeypatch.setattr(mod_embeddings, "gerar_embedding", fake_embedding)
    monkeypatch.setattr(mod_embeddings, "gerar_embeddings", fake_embeddings)

    import rag.base_vetorial as mod_bv

    class EmbeddingPassthrough:
        """Declara a dimensão sem calcular embeddings (dublê)."""

        def name(self):
            return "default"

        is_legacy = True

        def __call__(self, input):
            if isinstance(input, str):
                input = [input]
            return [[0.0] * 8 for _ in input]

    def ephemeral_cliente():
        import chromadb

        return chromadb.EphemeralClient()

    def colecao_teste():
        return ephemeral_cliente().get_or_create_collection(
            name="rag_documentos_teste", embedding_function=EmbeddingPassthrough()
        )

    monkeypatch.setattr(mod_bv, "obter_cliente", ephemeral_cliente)
    monkeypatch.setattr(mod_bv, "obter_colecao", colecao_teste)
    monkeypatch.setattr(mod_bv, "_colecao", None)


@pytest.mark.django_db
def test_isolamento_cross_department_vetor(vetor_ficticio, usuario_tenant):
    """Consulta no departamento B não retorna chunks do departamento A."""
    tenant = usuario_tenant["tenant"]
    dep_a = usuario_tenant["department"]
    dep_b = Department.objects.create(tenant=tenant, name="Financeiro")

    inserir_chunks(
        tenant_id=str(tenant.id),
        department_id=str(dep_a.id),
        chunks=[{"texto": "segredo do departamento A", "chroma_id": "id-a-1"}],
    )

    resultado_b = recuperar_chunks(
        tenant_id=str(tenant.id),
        department_id=str(dep_b.id),
        consulta="segredo",
        top_k=5,
    )

    assert resultado_b == []


@pytest.mark.django_db
def test_isolamento_entre_tenants(vetor_ficticio, usuario_tenant):
    """Consulta em outro tenant não retorna conhecimento de outro tenant."""
    dep_a = usuario_tenant["department"]
    outro_tenant = Tenant.objects.create(name="Empresa Concorrente")
    dep_outro = Department.objects.create(tenant=outro_tenant, name="Operações")

    inserir_chunks(
        tenant_id=str(dep_a.tenant_id),
        department_id=str(dep_a.id),
        chunks=[{"texto": "dado interno", "chroma_id": "id-tenant-a-1"}],
    )

    resultado_outro = recuperar_chunks(
        tenant_id=str(outro_tenant.id),
        department_id=str(dep_outro.id),
        consulta="dado",
        top_k=5,
    )

    assert resultado_outro == []
