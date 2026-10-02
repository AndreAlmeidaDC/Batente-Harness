"""Configuração do motor de RAG híbrido.

Centraliza acesso a variáveis de ambiente do app `rag`. Nenhuma chave de
LLM é lida aqui — isso é responsabilidade do roteador em `billing_byok`.

Prioridade do modelo de embeddings (do mais alto ao mais baixo):
  1. Variável de ambiente ``MODELO_EMBEDDINGS`` (configurada no .env ou shell)
  2. Configuração ``MODELO_EMBEDDINGS`` no Django settings
  3. Default: ``sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2``
"""

from pathlib import Path

from django.conf import settings

from harness_base_pme.settings.base import BASE_DIR

NEO4J_URI = getattr(settings, "NEO4J_URI", "neo4j://localhost:7687")
NEO4J_USERNAME = getattr(settings, "NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = getattr(settings, "NEO4J_PASSWORD", "")
NEO4J_TIMEOUT = getattr(settings, "NEO4J_TIMEOUT", 10)

CHROMA_DB_PATH = Path(getattr(settings, "CHROMA_DB_PATH", str(BASE_DIR / "data" / "chroma_db")))

MODELO_EMBEDDINGS = getattr(settings, "MODELO_EMBEDDINGS", "intfloat/multilingual-e5-large")
# T142: dimensão única do índice vetorial (rag_embeddings.embedding vector(N)).
# É a fonte única de verdade para validar modelo do tenant (rag.embeddings).
DIMENSAO_VETORIAL = getattr(settings, "DIMENSAO_VETORIAL", 1024)

COLECAO_VETORIAL = getattr(settings, "COLECAO_VETORIAL", "rag_documentos")

CHUNK_TAMANHO = getattr(settings, "RAG_CHUNK_TAMANHO", 5000)
CHUNK_OVERLAP = getattr(settings, "RAG_CHUNK_OVERLAP", 10)

AMOSTRA_PROTOTIPO = getattr(settings, "RAG_AMOSTRA_PROTOTIPO", 15)
AMOSTRA_DIVERSIDADE = getattr(settings, "RAG_AMOSTRA_DIVERSIDADE", 15)

MODELO_LLM = getattr(settings, "MODELO_LLM", "gpt-4o-mini")
