# TRACE: 008-alta-coesao-baixo-acoplamento | URLs da app skills. | sha256:54b3b736
"""URLs da app skills."""

from django.urls import path

from skills import views

app_name = "skills"

urlpatterns = [
    path("", views.skill_lista, name="skill_lista"),
    path("<uuid:skill_id>/", views.skill_detalhe, name="skill_detalhe"),
    path("nova/", views.skill_nova, name="skill_nova"),
    path("<uuid:skill_id>/editar/", views.skill_editar, name="skill_editar"),
    path("<uuid:skill_id>/excluir/", views.skill_excluir, name="skill_excluir"),
    path("<uuid:skill_id>/exportar/", views.skill_exportar, name="skill_exportar"),
    path("importar/", views.skill_importar, name="skill_importar"),
    path("importar-zip/", views.skill_importar_zip, name="skill_importar_zip"),
    path("link/<uuid:link_id>/toggle-ativa/", views.skill_toggle_ativa, name="skill_toggle_ativa"),
    path(
        "link/<uuid:link_id>/toggle-primaria/",
        views.skill_toggle_primaria,
        name="skill_toggle_primaria",
    ),
    path(
        "<uuid:skill_id>/rollback/<int:version_number>/",
        views.skill_rollback,
        name="skill_rollback",
    ),
    path("compilar/<uuid:template_id>/", views.skill_compilar, name="skill_compilar"),
]
