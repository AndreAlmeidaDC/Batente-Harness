# TRACE: 008-alta-coesao-baixo-acoplamento | Rotas de observabilidade LLM (T182). | sha256:f47752b8
"""Rotas de observabilidade LLM (T182).

O módulo existia sem ``urls.py`` e o template do dashboard não existia —
`dashboard_observabilidade` era código morto. As três views já exigem
autenticação e permissão de auditoria, e as APIs são escopadas ao tenant do
requerente.
"""

from django.urls import path

from observabilidade import dashboard

app_name = "observabilidade"

urlpatterns = [
    path("", dashboard.dashboard_observabilidade, name="dashboard"),
    path("metricas/tenant/<str:tenant_id>/", dashboard.metricas_tenant, name="metricas_tenant"),
    path(
        "metricas/agente/<str:agent_template_id>/",
        dashboard.metricas_agente,
        name="metricas_agente",
    ),
]
