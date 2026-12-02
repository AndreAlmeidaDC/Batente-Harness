# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app A2A Hub. | sha256:a3e56b26
"""URLs do app A2A Hub."""

from django.urls import path

from a2a_hub import views

app_name = "a2a_hub"

urlpatterns = [
    path("", views.a2a_lista, name="a2a_lista"),
    path("novo/", views.a2a_form, name="a2a_novo"),
    path("importar/", views.a2a_importar, name="a2a_importar"),
    path("<uuid:card_id>/", views.a2a_detalhe, name="a2a_detalhe"),
    path("<uuid:card_id>/editar/", views.a2a_form, name="a2a_editar"),
    path("<uuid:card_id>/toggle/", views.a2a_toggle, name="a2a_toggle"),
    path("<uuid:card_id>/testar/", views.a2a_testar, name="a2a_testar"),
]
