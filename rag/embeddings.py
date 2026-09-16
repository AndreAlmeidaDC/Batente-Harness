"""Embeddings via fastembed (ONNX local) ou APIs de mercado.

Suporta modelos locais (fastembed) e APIs externas (OpenAI, Google, etc).
Prioridade: config do tenant > env var > Django settings > default
(``intfloat/multilingual-e5-large``).

Modelos locais: sem dependencia de GPU.
Modelos de API: exigem chave de API configurada no TenantRagConfig.
"""

import logging
from typing import TYPE_CHECKING

from rag import config

if TYPE_CHECKING:
    from multi_tenant.models import Tenant

logger = logging.getLogger(__name__)

_MODELO_CACHE: dict[str, object] = {}
_E5_CACHE: dict[str, bool] = {}
_MODELO_ATUAL: str | None = None
_E5_ATUAL: bool = False

_API_PROVIDERS = {
    "api_openai": "openai",
    "api_google": "google",
    "api_huggingface": "huggingface",
    "api_anthropic": "anthropic",
    "api_cohere": "cohere",
}


def _resolver_modelo(tenant: "Tenant | None" = None) -> tuple[str, str]:
    """Resolve o modelo e a chave de API com prioridade.

    Returns:
        Tupla (nome_modelo, api_key).
    """
    if tenant is not None:
        try:
            from rag.models import TenantRagConfig
            rag_cfg = TenantRagConfig.objects.filter(tenant=tenant).first()
            if rag_cfg:
                return rag_cfg.modelo_embeddings, rag_cfg.embedding_api_key
        except Exception:  # noqa: BLE001
            pass

    return config.MODELO_EMBEDDINGS, ""


def _is_api_model(nome: str) -> bool:
    """Verifica se o modelo e de um provedor de API externo."""
    return nome in _API_PROVIDERS


def _obter_modelo_local(nome: str):
    """Carrega um modelo fastembed local."""
    from fastembed import TextEmbedding

    try:
        modelos = TextEmbedding.list_supported_models()
        nomes_suportados = [m["model"] for m in modelos]
    except Exception:  # noqa: BLE001
        nomes_suportados = []

    try:
        modelo = TextEmbedding(model_name=nome)
        return modelo
    except ValueError as exc:
        logger.error("Modelo de embeddings invalido: %s", nome)
        from rag.erros import ModeloEmbeddingInvalido
        raise ModeloEmbeddingInvalido(nome, nomes_suportados) from exc


def _obter_modelo_api(nome: str, api_key: str):
    """Cria um adaptador para modelo de API externo."""
    provider = _API_PROVIDERS.get(nome)
    if not provider:
        from rag.erros import ModeloEmbeddingInvalido
        raise ModeloEmbeddingInvalido(nome)

    if not api_key:
        from rag.erros import ModeloEmbeddingInvalido
        raise ModeloEmbeddingInvalido(
            nome,
            [f"Chave de API obrigatoria para o provedor {provider.upper()}. "
             "Configure em Configuracoes RAG > Chave de API."],
        )

    return {"type": "api", "provider": provider, "api_key": api_key, "model_name": nome}


def _obter_modelo(tenant: "Tenant | None" = None):
    """Carrega o modelo de embeddings (lazy, com cache por nome).

    Suporta modelos locais (fastembed) e APIs (OpenAI, Google, etc).
    """
    global _MODELO_ATUAL, _E5_ATUAL

    nome, api_key = _resolver_modelo(tenant)

    if nome in _MODELO_CACHE and _MODELO_ATUAL == nome:
        return _MODELO_CACHE[nome]

    if _is_api_model(nome):
        logger.info("Configurando modelo de API: %s", nome)
        modelo = _obter_modelo_api(nome, api_key)
        _E5 = False
    else:
        _E5 = "e5" in nome.lower() or "e5-" in nome.lower()
        logger.info("Carregando modelo local: %s (e5=%s)", nome, _E5)
        modelo = _obter_modelo_local(nome)

    _MODELO_CACHE[nome] = modelo
    _MODELO_ATUAL = nome
    _E5_ATUAL = _E5
    return modelo


def invalidar_cache(tenant: "Tenant | None" = None):
    """Forca recarregamento do modelo na proxima chamada."""
    global _MODELO_ATUAL
    _MODELO_ATUAL = None
    _MODELO_CACHE.clear()
    _E5_CACHE.clear()
    logger.info("Cache de embeddings invalidado")


def _preparar(texto: str, consulta: bool = False) -> str:
    """Aplica o prefixo recomendado pelo modelo."""
    texto = texto.strip()
    if _E5_ATUAL:
        return f"query: {texto}" if consulta else f"passage: {texto}"
    return texto


async def _gerar_embeddings_api(
    textos: list[str],
    modelo: dict,
    *,
    batch_size: int = 32,
) -> list[list[float]]:
    """Gera embeddings via API externa (OpenAI, Google, etc)."""
    import httpx

    provider = modelo["provider"]
    api_key = modelo["api_key"]

    if provider == "openai":
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"input": textos, "model": "text-embedding-3-large"},
                timeout=60.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]

    elif provider == "huggingface":
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api-inference.huggingface.co/pipeline/feature-extraction/sentence-transformers/all-MiniLM-L6-v2",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"inputs": textos},
                timeout=60.0,
            )
            resp.raise_for_status()
            return resp.json()

    elif provider == "google":
        async with httpx.AsyncClient() as client:
            results = []
            for texto in textos:
                resp = await client.post(
                    f"https://us-central1-aiplatform.googleapis.com/v1/projects/PROJECT/locations/us-central1/endpoints/ENDPOINT:predict",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"instances": [{"content": texto}]},
                    timeout=60.0,
                )
                resp.raise_for_status()
                results.append(resp.json()["predictions"][0]["embeddings"])
            return results

    else:
        from rag.erros import ModeloEmbeddingInvalido
        raise ModeloEmbeddingInvalido(
            modelo["model_name"],
            [f"Provedor {provider} ainda nao implementado para embeddings."],
        )


def _gerar_embeddings_api_sync(
    textos: list[str],
    modelo: dict,
    *,
    batch_size: int = 32,
) -> list[list[float]]:
    """Wrapper sincrono para APIs de embeddings."""
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(
                asyncio.run,
                _gerar_embeddings_api(textos, modelo, batch_size=batch_size),
            )
            return future.result()
    else:
        return asyncio.run(_gerar_embeddings_api(textos, modelo, batch_size=batch_size))


def gerar_embeddings(
    textos: list[str],
    *,
    consulta: bool = False,
    batch_size: int = 32,
    tenant: "Tenant | None" = None,
) -> list[list[float]]:
    """Gera embeddings para uma lista de textos em lotes.

    Suporta modelos locais (fastembed) e APIs externas.
    """
    if not textos:
        return []

    modelo = _obter_modelo(tenant)

    if isinstance(modelo, dict) and modelo.get("type") == "api":
        return _gerar_embeddings_api_sync(textos, modelo, batch_size=batch_size)

    preparados = [_preparar(t, consulta=consulta) for t in textos]
    vetores = list(modelo.embed(preparados, batch_size=batch_size))
    return [v.tolist() for v in vetores]


def gerar_embedding(
    texto: str,
    *,
    consulta: bool = False,
    tenant: "Tenant | None" = None,
) -> list[float]:
    """Gera o embedding de um unico texto."""
    return gerar_embeddings([texto], consulta=consulta, tenant=tenant)[0]
