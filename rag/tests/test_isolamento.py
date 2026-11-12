# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de isolamento cross-department na recuperação (vetor e grafo). | sha256:4bc0ae04
"""Testes de isolamento cross-department/tenant na fachada EpochDB (T040).

Invariante RN-03: nenhum índice/busca cruza tenant — vazamento aqui é
falha de teste. Roda sobre o EpochDB embarcado (``tmp_path``) com embedder
falso de similaridade léxica: sem rede, sem modelo, sem Postgres.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import httpx
import pytest
from django.test import override_settings

from multi_tenant.models import Department, Tenant
from rag import backend_vetorial, config, embeddings
from rag.recuperador import recuperar_chunks


def _vetor(texto: str, dim: int) -> list[float]:
    """Vetor determinístico por palavra (textos com palavra em comum ficam próximos)."""
    tokens = [token for token in texto.lower().split() if token] or [texto]
    soma = [0.0] * dim
    for token in tokens:
        semente = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")
        for indice in range(dim):
            semente = (semente * 6364136223846793005 + 1442695040888963407) % (2**64)
            soma[indice] += (semente / 2**64) - 0.5
    norma = math.sqrt(sum(valor * valor for valor in soma)) or 1.0
    return [valor / norma for valor in soma]


@pytest.fixture
def fachada_epochdb(tmp_path, monkeypatch) -> Any:
    """Fachada ligada pela flag, com embedder falso e índice em ``tmp_path``."""
    from rag.services import fachada_vetorial_epochdb as fachada

    dim = config.DIMENSAO_VETORIAL
    modelo, _provedor = embeddings.resolver_modelo_embed(None)
    fingerprint = config.fingerprint_indice(modelo, dim)

    def responder(requisicao: httpx.Request) -> httpx.Response:
        dados = json.loads(requisicao.content)
        return httpx.Response(
            200,
            json={
                "vetores": [_vetor(texto, dim) for texto in dados["textos"]],
                "dim": dim,
                "fingerprint": fingerprint,
            },
            request=requisicao,
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    criar_real = fachada.criar_backend_epochdb

    def criar_com_falso(**kwargs: Any) -> Any:
        kwargs["cliente_http"] = cliente
        return criar_real(**kwargs)

    monkeypatch.setattr(fachada, "criar_backend_epochdb", criar_com_falso)
    with override_settings(
        EPOCHDB_URL="",
        EPOCHDB_STORAGE_DIR=str(tmp_path),
        RAG_EMBED_URL="http://app",
    ):
        try:
            yield fachada
        finally:
            fachada.limpar_cache()
    cliente.close()


@pytest.mark.django_db
def test_isolamento_cross_department_vetor(fachada_epochdb, usuario_tenant):
    """Consulta no departamento B não retorna chunks do departamento A."""
    tenant = usuario_tenant["tenant"]
    dep_a = usuario_tenant["department"]
    dep_b = Department.objects.create(tenant=tenant, name="Financeiro")

    backend_vetorial.inserir_chunks(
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
def test_isolamento_entre_tenants(fachada_epochdb, usuario_tenant):
    """Consulta em outro tenant não retorna conhecimento de outro tenant."""
    dep_a = usuario_tenant["department"]
    outro_tenant = Tenant.objects.create(name="Empresa Concorrente")
    dep_outro = Department.objects.create(tenant=outro_tenant, name="Operações")

    backend_vetorial.inserir_chunks(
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
