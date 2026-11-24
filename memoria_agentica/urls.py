# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app Memoria Agêntica. | sha256:3ba48a82
# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app memoria_agentica. | sha256:pendente
"""URLs do app Memoria Agêntica."""

from django.urls import path

from . import views

app_name = "memoria_agentica"

urlpatterns = [
    path(
        "configuracao/",
        views.configuracao_memoria,
        name="configuracao",
    ),
    path(
        "memorias/",
        views.listar_memorias,
        name="listar_memorias",
    ),
    path(
        "revisar-dreaming/",
        views.revisar_dreaming,
        name="revisar_dreaming",
    ),
]
