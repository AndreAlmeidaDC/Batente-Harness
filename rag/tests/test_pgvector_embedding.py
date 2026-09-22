"""Tests for RAG with PostgreSQL pgvector backend."""

import pytest
from django.test import TestCase
from unittest.mock import MagicMock, patch

# Teste para verificar a dimensão do embedding
def test_embedding_dimension_1024():
    """Verifica se o modelo de embedding gera 1024 dimensões."""
    from rag.embeddings import gerar_embedding
    
    # Usar o modelo configurado (intfloat/multilingual-e5-large = 1024 dims)
    embedding = gerar_embedding("teste de embedding", consulta=True)
    
    # Verificar que o embedding tem 1024 dimensões
    assert len(embedding) == 1024, f"Esperado 1024 dimensões, obtido {len(embedding)}"

# Teste para verificar se o modelo atual é o intfloat/multilingual-e5-large
def test_modelo_embedding_atual():
    """Verifica se o modelo atual é intfloat/multilingual-e5-large."""
    from rag.config import MODELO_EMBEDDINGS
    
    assert MODELO_EMBEDDINGS == "intfloat/multilingual-e5-large"