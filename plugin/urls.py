# TRACE: 008-alta-coesao-baixo-acoplamento | URLs da biblioteca de plugins. | sha256:074cdaae
"""URLs da biblioteca de plugins."""

from django.urls import path

from . import views

app_name = "plugin"

urlpatterns = [
    # Lista principal
    path("", views.plugin_lista, name="plugin_lista"),
    path("ativar/<uuid:preset_id>/", views.plugin_ativar, name="plugin_ativar"),
    path(
        "ativar/<uuid:preset_id>/submit/", views.plugin_ativar_submit, name="plugin_ativar_submit"
    ),
    path("detalhe/<uuid:activation_id>/", views.plugin_detalhe, name="plugin_detalhe"),
    path("toggle/<uuid:activation_id>/", views.plugin_toggle, name="plugin_toggle"),
    path("desativar/<uuid:activation_id>/", views.plugin_desativar, name="plugin_desativar"),
    path("preset/<uuid:preset_id>/", views.plugin_detalhe_preset, name="plugin_detalhe_preset"),
    path("importar/", views.plugin_importar, name="plugin_importar"),
]
