# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da agregação de tokens por dia/provedor do dashboard. | sha256:e3081662
# TRACE: 008-alta-coesao-baixo-acoplamento | Agregação de tokens do dashboard em consulta única. | sha256:pendente
"""Testes da agregação de tokens por dia/provedor do dashboard."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from agente_runtime.models import CustoRecurso
from interface_no_code.views.dashboard import _coletar_tokens_por_dia
from multi_tenant.models import Tenant

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def _custo(tenant, provedor: str, quantidade: int, quando) -> None:
    registro = CustoRecurso.objects.create(
        tenant=tenant,
        momento="execucao",
        recurso="llm",
        provedor=provedor,
        quantidade=quantidade,
    )
    # auto_now_add ignora o valor no create; o update fixa a data do cenário.
    CustoRecurso.objects.filter(pk=registro.pk).update(created_at=quando)


@pytest.mark.django_db
def test_agrega_por_dia_e_provedor_em_uma_consulta():
    tenant = Tenant.objects.create(name="Dash Único", active_plan_status="ACTIVE")
    hoje = timezone.now().date()
    agora = timezone.now()

    _custo(tenant, "openai/gpt-4", 100, agora)
    _custo(tenant, "openai/gpt-4o", 50, agora)
    _custo(tenant, "desconhecido/x", 30, agora)
    _custo(tenant, "openai/gpt-4", 999, agora - timedelta(days=10))

    with CaptureQueriesContext(connection) as consultas:
        dias, maximo = _coletar_tokens_por_dia(tenant, {"openai"}, hoje, DIAS)

    assert len(consultas.captured_queries) == 1
    assert maximo == 180

    ultimo = dias[-1]
    assert ultimo["total"] == 180
    assert ultimo["por_provedor"]["openai"] == 150
    assert ultimo["por_provedor"]["outro"] == 30

    # O registro de 10 dias atrás fica fora da janela de 7 dias.
    assert all(dia["total"] == 0 for dia in dias[:-1])


@pytest.mark.django_db
def test_sem_provedores_conhecidos_tudo_vira_outro():
    tenant = Tenant.objects.create(name="Dash Outro", active_plan_status="ACTIVE")
    hoje = timezone.now().date()

    _custo(tenant, "desconhecido/x", 42, timezone.now())

    dias, maximo = _coletar_tokens_por_dia(tenant, set(), hoje, DIAS)

    assert maximo == 42
    assert dias[-1]["por_provedor"] == {"outro": 42}
