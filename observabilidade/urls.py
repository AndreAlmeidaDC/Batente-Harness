# TRACE: 008-alta-coesao-baixo-acoplamento | Rotas de observabilidade LLM (T182). | sha256:21c48de6
"""Rotas de observabilidade LLM (T182).

O módulo existia sem ``urls.py`` e o template do dashboard não existia —
`dashboard_observabilidade` era código morto. As três views já exigem
autenticação e permissão de auditoria, e as APIs são escopadas ao tenant do
requerente.
"""

from django.urls import path

from observabilidade import dashboard, views_rag_trilha

app_name = "observabilidade"

urlpatterns = [
    path("", dashboard.dashboard_observabilidade, name="dashboard"),
    path("metricas/tenant/<str:tenant_id>/", dashboard.metricas_tenant, name="metricas_tenant"),
    path(
        "metricas/agente/<str:agent_template_id>/",
        dashboard.metricas_agente,
        name="metricas_agente",
    ),
    # ── Auditoria de trilhas RAG ──
    path("rag/trilhas/", views_rag_trilha.lista_trilhas_rag, name="rag_trilhas_lista"),
    path(
        "rag/trilhas/<str:trilha_id>/",
        views_rag_trilha.detalhe_trilha_rag,
        name="rag_trilha_detalhe",
    ),
    path(
        "rag/trilhas/<str:trilha_id>/justificativa/",
        views_rag_trilha.editar_justificativa_rag,
        name="rag_trilha_justificativa",
    ),
    path(
        "rag/api/trilhas/<str:trilha_id>/",
        views_rag_trilha.api_trilha_rag,
        name="rag_trilha_api",
    ),
]
