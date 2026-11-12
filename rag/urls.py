# TRACE: 008-alta-coesao-baixo-acoplamento | Rotas internas do app RAG — expostas só na rede interna do Compose. | sha256:dac4f20e
"""Rotas internas do app RAG — expostas só na rede interna do Compose."""

from django.urls import path

from rag import views_internal

app_name = "rag"

urlpatterns = [
    path("embed/", views_internal.internal_embed, name="embed_interno"),
]
