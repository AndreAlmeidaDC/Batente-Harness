# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app Ferramentas. | sha256:15718607
"""URLs do app Ferramentas."""

from django.urls import path

from ferramentas import views

app_name = "ferramentas"

urlpatterns = [
    path("", views.ferramenta_lista, name="lista"),
    path("biblioteca/", views.biblioteca_tools, name="biblioteca"),
    path("nova/", views.ferramenta_form, name="ferramenta_nova"),
    path("<uuid:tool_id>/", views.ferramenta_detalhe, name="ferramenta_detalhe"),
    path("<uuid:tool_id>/editar/", views.ferramenta_form, name="ferramenta_editar"),
    path("<uuid:tool_id>/toggle/", views.ferramenta_toggle, name="ferramenta_toggle"),
    path("<uuid:tool_id>/deletar/", views.ferramenta_deletar, name="ferramenta_deletar"),
    # ── Raízes Autorizadas (ferramentas_os) ─────────────────────────
    path("raizes/", views.raizes_autorizadas_lista, name="raizes_lista"),
    path("raizes/nova/", views.raiz_autorizada_criar, name="raiz_criar"),
    path("raizes/<uuid:raiz_id>/editar/", views.raiz_autorizada_editar, name="raiz_editar"),
    path("raizes/<uuid:raiz_id>/excluir/", views.raiz_autorizada_excluir, name="raiz_excluir"),
]
