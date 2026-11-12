# TRACE: 008-alta-coesao-baixo-acoplamento | Embeddings via fastembed (ONNX local) ou APIs de mercado. | sha256:25a1071c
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
from rag.erros import RagErro
from rag.services.politica_modelos import (
    decidir_envio,
    registrar_decisao,
    segredo_do_provedor,
)

if TYPE_CHECKING:
    from multi_tenant.models import Tenant

logger = logging.getLogger(__name__)

# T143: cache SOMENTE de modelos locais (fastembed), chaveado por nome —
# modelo local e puro/sem estado, seguro para compartilhar entre tenants.
# Modelos de API nunca sao cacheados: o adaptador carrega a chave do
# tenant na propria chamada (cachear cruzaria credenciais entre PMEs).
_MODELO_CACHE: dict[str, object] = {}

_API_PROVIDERS = {
    "api_openai": "openai",
    "api_google": "google",
    "api_huggingface": "huggingface",
    "api_anthropic": "anthropic",
    "api_cohere": "cohere",
}

# T142: dimensao que cada modelo do choices produz COMO CONFIGURADO.
# e5/openai(truncado via "dimensions")/voyage/cohere = 1024 (igual ao indice);
# google/huggingface sao fixos em 768/384 e por isso incompativeis.
DIMENSOES_MODELOS: dict[str, int] = {
    "intfloat/multilingual-e5-large": 1024,
    "api_openai": 1024,
    "api_anthropic": 1024,
    "api_cohere": 1024,
    "api_google": 768,
    "api_huggingface": 384,
}


def erro_dimensao_modelo(modelo: str) -> str | None:
    """Valida um modelo de embeddings contra a dimensao do indice (T142).

    Fonte unica usada por ``TenantRagConfig.clean()`` e pela view de
    configuracoes — uma validacao, dois portoes.

    Args:
        modelo: valor do campo ``modelo_embeddings``.

    Returns:
        Mensagem de erro pt-BR, ou None se o modelo for compativel.
    """
    dim = DIMENSOES_MODELOS.get(modelo)
    if dim is None:
        return f"Modelo de embeddings invalido: '{modelo}'."
    if dim != config.DIMENSAO_VETORIAL:
        return (
            f"Modelo '{modelo}' gera {dim} dimensoes, mas o indice exige "
            f"{config.DIMENSAO_VETORIAL}. Escolha outro modelo em Configuracoes RAG."
        )
    return None


def _validar_dimensao(vetores: list[list[float]]) -> None:
    """Garante que os vetores gerados casem com a dimensao do indice (T142).

    Args:
        vetores: embeddings gerados (todos do mesmo lote/modelo).

    Raises:
        DimensaoEmbeddingIncompativel: dimensao diferente da esperada.
    """
    if not vetores:
        return
    obtido = len(vetores[0])
    if obtido != config.DIMENSAO_VETORIAL:
        from rag.erros import DimensaoEmbeddingIncompativel

        raise DimensaoEmbeddingIncompativel(esperado=config.DIMENSAO_VETORIAL, obtido=obtido)


def _nome_modelo(tenant: "Tenant | None" = None) -> str:
    """Nome do modelo de embeddings do tenant, SEM resolver segredo.

    Caminho da política (T008): a decisão de processamento externo precisa
    do nome do modelo antes de qualquer toque em vault ou provedor, para que
    uma negativa não dispare rede.
    """
    if tenant is None:
        return config.MODELO_EMBEDDINGS
    try:
        from rag.models import TenantRagConfig

        rag_cfg = TenantRagConfig.objects.filter(tenant=tenant).first()
        return rag_cfg.modelo_embeddings if rag_cfg else config.MODELO_EMBEDDINGS
    except Exception:  # noqa: BLE001 - config ausente não pode derrubar o embed
        logger.warning(
            "Falha ao ler TenantRagConfig; usando modelo global padrao",
            exc_info=True,
        )
        return config.MODELO_EMBEDDINGS


def _resolver_modelo(tenant: "Tenant | None" = None) -> tuple[str, str]:
    """Resolve o modelo e o segredo do provedor com prioridade.

    Segredo de provedor externo vem do app (vault > configuração do tenant,
    ver ``politica_modelos.segredo_do_provedor``) — nunca de request nem de
    env do serviço EpochDB.

    Returns:
        Tupla (nome_modelo, segredo).

    Raises:
        ModeloSemSegredo: provedor externo autorizado sem chave configurada.
    """
    if tenant is not None:
        try:
            from rag.models import TenantRagConfig

            rag_cfg = TenantRagConfig.objects.filter(tenant=tenant).first()
            if rag_cfg:
                if _is_api_model(rag_cfg.modelo_embeddings):
                    return rag_cfg.modelo_embeddings, segredo_do_provedor(tenant)
                return rag_cfg.modelo_embeddings, ""
        except RagErro:
            raise
        except Exception:  # noqa: BLE001 - config ausente não pode derrubar o embed
            logger.warning(
                "Falha ao ler TenantRagConfig; usando modelo global padrao",
                exc_info=True,
            )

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
            [
                f"Chave de API obrigatoria para o provedor {provider.upper()}. "
                "Configure em Configuracoes RAG > Chave de API."
            ],
        )

    return {"type": "api", "provider": provider, "api_key": api_key, "model_name": nome}


def _carregar_modelo(tenant: "Tenant | None" = None) -> tuple[str, object]:
    """Resolve nome e modelo de embeddings (T143).

    Modelos locais (fastembed) entram no cache por nome (sem estado,
    compartilhavel entre tenants). Modelos de API nunca sao cacheados —
    o adaptador carrega a chave de API do tenant na propria chamada,
    sem risco de uma PME receber a credencial de outra.

    Args:
        tenant: tenant dono da config (None = modelo global padrao).

    Returns:
        Tupla ``(nome, modelo)``.
    """
    nome, api_key = _resolver_modelo(tenant)

    if _is_api_model(nome):
        logger.info("Configurando modelo de API: %s", nome)
        return nome, _obter_modelo_api(nome, api_key)

    if nome not in _MODELO_CACHE:
        logger.info("Carregando modelo local: %s (e5=%s)", nome, _e5(nome))
        _MODELO_CACHE[nome] = _obter_modelo_local(nome)
    return nome, _MODELO_CACHE[nome]


def _e5(nome: str) -> bool:
    """True se o modelo local usa os prefixos e5 (query:/passage:)."""
    return "e5" in nome.lower()


def invalidar_cache(tenant: "Tenant | None" = None):
    """Forca recarregamento dos modelos locais na proxima chamada.

    Args:
        tenant: aceito por compatibilidade — o cache e por nome de modelo
            (sem estado), entao a invalidacao limpa todos os locais.
    """
    _MODELO_CACHE.clear()
    logger.info("Cache de embeddings invalidado")


def _preparar(texto: str, *, consulta: bool = False, e5: bool = False) -> str:
    """Aplica o prefixo recomendado pelo modelo (funcao pura — T143).

    O prefixo e decidido pelo modelo da chamada (parametro ``e5``), nunca
    por estado global: duas PMEs com modelos diferentes nao contaminam
    o preparo uma da outra.

    Args:
        texto: entrada.
        consulta: True para o lado query (prefixo ``query:``).
        e5: True se o modelo usa prefixos e5.

    Returns:
        Texto preparado.
    """
    texto = texto.strip()
    if e5:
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
                json={
                    "input": textos,
                    "model": "text-embedding-3-large",
                    # T142: trunca 3072d para a dimensao unica do indice
                    "dimensions": config.DIMENSAO_VETORIAL,
                },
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

    Suporta modelos locais (fastembed) e APIs externas. O envio a provedor
    externo passa antes pela política corporativa fail-closed (T008/RF-11):
    negativa = ``ProcessamentoExternoNegado`` **antes** de resolver segredo
    ou tocar rede.
    """
    if not textos:
        return []

    nome = _nome_modelo(tenant)
    decisao = decidir_envio(
        tenant,
        modelo=nome,
        provedor_externo=_API_PROVIDERS.get(nome),
        dimensao=config.DIMENSAO_VETORIAL,
    )
    registrar_decisao(decisao)
    decisao.exigir_permitido()

    nome, modelo = _carregar_modelo(tenant)

    if isinstance(modelo, dict) and modelo.get("type") == "api":
        vetores = _gerar_embeddings_api_sync(textos, modelo, batch_size=batch_size)
        _validar_dimensao(vetores)
        return vetores

    e5 = _e5(nome)
    preparados = [_preparar(t, consulta=consulta, e5=e5) for t in textos]
    vetores = [v.tolist() for v in modelo.embed(preparados, batch_size=batch_size)]
    _validar_dimensao(vetores)
    return vetores


def gerar_embedding(
    texto: str,
    *,
    consulta: bool = False,
    tenant: "Tenant | None" = None,
) -> list[float]:
    """Gera o embedding de um unico texto."""
    return gerar_embeddings([texto], consulta=consulta, tenant=tenant)[0]


def resolver_modelo_embed(tenant: "Tenant | None" = None) -> tuple[str, str]:
    """Resolve o modelo de embeddings efetivo para o tenant informado.

    Resolve apenas o **nome** e o provedor (sem segredo): é o caminho do
    fingerprint e da política, seguro de chamar antes de decidir envio.

    Args:
        tenant: dono dos textos; ``None`` usa a configuração global.

    Returns:
        Tupla ``(nome_modelo, provedor)`` — provedor é ``"local"`` ou ``"api"``.
    """
    nome = _nome_modelo(tenant)
    return nome, ("api" if _is_api_model(nome) else "local")
