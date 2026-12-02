# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app de auditoria. | sha256:3b0bedac
"""URLs do app de auditoria."""

from django.urls import path

from . import views

app_name = "auditoria"

urlpatterns = [
    path("", views.dashboard_auditoria, name="dashboard"),
    path("sessao/<uuid:session_id>/timeline/", views.sessao_timeline, name="sessao_timeline"),
    path("sessao/<uuid:session_id>/grafo/", views.sessao_grafo, name="sessao_grafo"),
    path("custos/", views.relatorio_custos, name="relatorio_custos"),
    path("exportar/csv/", views.exportar_csv, name="exportar_csv"),
    path("exportar/json/", views.exportar_json, name="exportar_json"),
]
