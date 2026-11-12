# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do motor de RAG híbrido. | sha256:e2f2de7f
"""Configuração do motor de RAG híbrido.

Centraliza acesso a variáveis de ambiente do app `rag`. Nenhuma chave de
LLM é lida aqui — isso é responsabilidade do roteador em `billing_byok`.

Prioridade do modelo de embeddings (do mais alto ao mais baixo):
  1. Variável de ambiente ``MODELO_EMBEDDINGS`` (configurada no .env ou shell)
  2. Configuração ``MODELO_EMBEDDINGS`` no Django settings
  3. Default: ``sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2``
"""

from django.conf import settings

MODELO_EMBEDDINGS = getattr(settings, "MODELO_EMBEDDINGS", "intfloat/multilingual-e5-large")
# T142: dimensão única do índice vetorial do EpochDB.
# É a fonte única de verdade para validar modelo do tenant (rag.embeddings).
DIMENSAO_VETORIAL = getattr(settings, "DIMENSAO_VETORIAL", 1024)

CHUNK_TAMANHO = getattr(settings, "RAG_CHUNK_TAMANHO", 1200)
CHUNK_OVERLAP = getattr(settings, "RAG_CHUNK_OVERLAP", 20)
CHUNK_OVERLAP_TIPO = getattr(settings, "RAG_CHUNK_OVERLAP_TIPO", "percentual")

AMOSTRA_PROTOTIPO = getattr(settings, "RAG_AMOSTRA_PROTOTIPO", 15)
AMOSTRA_DIVERSIDADE = getattr(settings, "RAG_AMOSTRA_DIVERSIDADE", 15)

MODELO_LLM = getattr(settings, "MODELO_LLM", "gpt-4o-mini")

# ── Re-ranking e diversidade (MMR) ───────────────────────────────────────
MMR_HABILITADO = getattr(settings, "RAG_MMR_HABILITADO", True)
MMR_LAMBDA = getattr(settings, "RAG_MMR_LAMBDA", 0.5)  # 0 = só diversidade, 1 = só similaridade
MMR_TOP_K_FINAL = getattr(settings, "RAG_MMR_TOP_K_FINAL", 8)

# ── Top-k por camada (união de escopos) ──────────────────────────────────
TOP_K_POR_CAMADA = getattr(
    settings,
    "RAG_TOP_K_POR_CAMADA",
    {"agente": 8, "departamento": 6, "empresa": 6},
)

# ── Cache de consulta (embeddings de consulta por tenant) ────────────────
CACHE_CONSULTA_HABILITADO = getattr(settings, "RAG_CACHE_CONSULTA_HABILITADO", True)
CACHE_CONSULTA_TTL_SEGUNDOS = getattr(settings, "RAG_CACHE_CONSULTA_TTL_SEGUNDOS", 3600)


def fingerprint_indice(modelo: str, dimensao: int) -> str:
    """Fingerprint canonico do indice vetorial (modelo + dimensao).

    E a identidade unica construida no indice e devolvida pela view interna
    de embeddings: divergencia indica indice gravado com outro modelo. Vive
    aqui (e nao em ``embeddings``) porque e derivado das duas constantes de
    config e precisa ser acessivel a qualquer camada — inclusive a de
    politica de processamento externo — sem ciclos de import.
    """
    return f"{modelo}@{dimensao}"
