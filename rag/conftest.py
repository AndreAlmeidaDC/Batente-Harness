# TRACE: 008-alta-coesao-baixo-acoplamento | Fixtures compartilhadas para os testes do app rag. | sha256:26c88f29
"""Fixtures compartilhadas para os testes do app rag."""

import pytest

from multi_tenant.models import Department, Tenant


@pytest.fixture
def usuario_tenant(db):
    """Cria tenant + departamento + usuario e retorna dict para os testes."""
    tenant = Tenant.objects.create(name="Tenant Teste RAG")
    department = Department.objects.create(tenant=tenant, name="TI")
    return {"tenant": tenant, "department": department}
