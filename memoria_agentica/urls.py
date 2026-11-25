# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app Memoria Agêntica. | sha256:8ef781b6
"""URLs do app Memoria Agêntica."""

from django.urls import path

from . import views

app_name = "memoria_agentica"

urlpatterns = [
    path("configuracao/", views.configuracao_memoria, name="configuracao"),
    path("memorias/", views.listar_memorias, name="listar_memorias"),
    path("revisar-dreaming/", views.revisar_dreaming, name="revisar_dreaming"),
    path("metricas/", views.metricas_memoria, name="metricas"),
    path("dashboard/", views.dashboard_memoria, name="dashboard"),
    path("metricas/prometheus/", views.metricas_prometheus, name="metricas_prometheus"),
]
