# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do app super_admin. | sha256:f892c4a3
"""URLs do app super_admin."""

from django.urls import path

from . import views

app_name = "super_admin"

urlpatterns = [
    path("primeiro-acesso/", views.primeiro_acesso, name="primeiro_acesso"),
    path("", views.portal, name="portal"),
    path("tenants/criar/", views.tenant_form, name="tenant_criar"),
    path("tenants/<uuid:tenant_id>/", views.tenant_detalhe, name="tenant_detalhe"),
    path(
        "tenants/<uuid:tenant_id>/editar/",
        views.tenant_form,
        name="tenant_editar",
    ),
    path(
        "tenants/<uuid:tenant_id>/resetar-senha/",
        views.tenant_resetar_senha,
        name="tenant_resetar_senha",
    ),
    path(
        "tenants/<uuid:tenant_id>/excluir/",
        views.tenant_excluir,
        name="tenant_excluir",
    ),
    path("super-users/", views.super_users, name="super_users"),
    path("super-users/criar/", views.criar_super_user, name="criar_super_user"),
    path(
        "super-users/<int:user_id>/resetar-senha/",
        views.resetar_senha,
        name="resetar_senha",
    ),
]
