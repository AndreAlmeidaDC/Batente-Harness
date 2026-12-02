# TRACE: 008-alta-coesao-baixo-acoplamento | View interna ''POST /internal/embed/'': embedder proxy do EpochDB (M04). | sha256:3abaa125
"""View interna ``POST /internal/embed/``: embedder proxy do EpochDB (M04).

Contrato em `_reversa_forward/009-epochdb-banco-unico-rag/interfaces/embed-internal.md`.
Rota exposta só na rede interna (rede `backend` do Compose) e protegida por
``RAG_EMBED_TOKEN`` quando configurado; nenhum texto ou credencial é logado.
"""

from __future__ import annotations

import hmac
import json
import logging
import time
from typing import Any
from uuid import UUID

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from multi_tenant.models import Tenant
from rag import config, embeddings
from rag.erros import (
    DimensaoEmbeddingIncompativel,
    ModeloEmbeddingInvalido,
    ProcessamentoExternoNegado,
)

logger = logging.getLogger(__name__)

LIMITE_TEXTOS = 64
LIMITE_CHARS_TEXTO = 32_000


@csrf_exempt
@require_http_methods(["POST"])
def internal_embed(request: HttpRequest) -> JsonResponse:
    """Gera embeddings para o EpochDB: view fina, sem segredo no request.

    Args:
        request: ``POST`` JSON com ``tenant``, ``textos``, ``consulta`` e
            opcionais ``index_fingerprint``/``agent_template_id``/``session_id``.

    Returns:
        ``200`` com vetores e identidade do índice; ``503`` token ausente em
        produção; ``403`` token/escopo; ``400`` corpo inválido; ``409`` índice
        incompatível; ``502`` provedor.
    """
    erro_token = _erro_token(request)
    if erro_token is not None:
        return erro_token

    corpo = _corpo_json(request)
    if corpo is None:
        return JsonResponse({"erro": "corpo_invalido"}, status=400)

    erro = _validar_corpo(corpo)
    if erro:
        return JsonResponse({"erro": erro}, status=400)

    tenant = _resolver_tenant(str(corpo["tenant"]))
    if tenant is None:
        return JsonResponse({"erro": "tenant_invalido"}, status=400)

    modelo, provedor = embeddings.resolver_modelo_embed(tenant)
    fingerprint = config.fingerprint_indice(modelo, config.DIMENSAO_VETORIAL)
    enviado = corpo.get("index_fingerprint")
    if enviado is not None and enviado != fingerprint:
        return _resposta_indice_incompativel()

    textos = list(corpo["textos"])
    consulta = bool(corpo["consulta"])
    inicio = time.monotonic()
    try:
        vetores = embeddings.gerar_embeddings(textos, consulta=consulta, tenant=tenant)
    except ProcessamentoExternoNegado as exc:
        logger.warning(
            "embed negado pela política corporativa | tenant=%s modelo=%s motivo=%s",
            tenant.id,
            exc.modelo,
            exc.motivo,
        )
        return JsonResponse({"erro": "provedor_nao_autorizado"}, status=403)
    except DimensaoEmbeddingIncompativel:
        logger.warning(
            "embed recusado: dimensão divergente do índice | tenant=%s modelo=%s",
            tenant.id,
            modelo,
        )
        return _resposta_indice_incompativel()
    except ModeloEmbeddingInvalido:
        logger.warning("embed recusado: modelo inválido | tenant=%s modelo=%s", tenant.id, modelo)
        return JsonResponse({"erro": "provedor_indisponivel"}, status=502)
    except Exception:
        logger.exception(
            "embed falhou no provedor | tenant=%s modelo=%s provedor=%s",
            tenant.id,
            modelo,
            provedor,
        )
        return JsonResponse({"erro": "provedor_indisponivel"}, status=502)

    duracao_ms = int((time.monotonic() - inicio) * 1000)
    logger.info(
        "embed ok | tenant=%s modelo=%s provedor=%s dim=%s n=%s consulta=%s ms=%s",
        tenant.id,
        modelo,
        provedor,
        config.DIMENSAO_VETORIAL,
        len(vetores),
        consulta,
        duracao_ms,
    )
    return JsonResponse(
        {
            "vetores": vetores,
            "provedor": provedor,
            "modelo": modelo,
            "dim": config.DIMENSAO_VETORIAL,
            "fingerprint": fingerprint,
        }
    )


def _erro_token(request: HttpRequest) -> JsonResponse | None:
    """Guarda de credencial: 503 sem token em produção, 403 em divergência.

    Fora de ``DEBUG`` a rota recusa mesmo sem ``RAG_EMBED_TOKEN``: sem essa
    trava, o custo do modelo do tenant (local ou BYOK) ficaria à disposição
    de qualquer um que alcance a porta da app.
    """
    esperado = str(getattr(settings, "RAG_EMBED_TOKEN", "") or "")
    if not esperado:
        if settings.DEBUG:
            return None
        logger.error("embed sem RAG_EMBED_TOKEN fora de DEBUG — recusando")
        return JsonResponse({"erro": "token_nao_configurado"}, status=503)

    recebido = request.headers.get("X-Embed-Token", "")
    if not hmac.compare_digest(recebido, esperado):
        return JsonResponse({"erro": "token_invalido"}, status=403)
    return None


def _corpo_json(request: HttpRequest) -> dict[str, Any] | None:
    """Lê o corpo JSON; ``None`` quando ausente ou malformado."""
    try:
        dados = json.loads(request.body or b"")
    except ValueError:
        return None
    return dados if isinstance(dados, dict) else None


def _validar_corpo(corpo: dict[str, Any]) -> str | None:
    """Valida os campos do contrato; devolve o detalhe do erro ou ``None``."""
    if not isinstance(corpo.get("tenant"), str) or not corpo["tenant"].strip():
        return "tenant_obrigatorio"

    textos = corpo.get("textos")
    if not isinstance(textos, list) or not textos or len(textos) > LIMITE_TEXTOS:
        return "textos_invalidos"
    if any(
        not isinstance(texto, str) or not texto or len(texto) > LIMITE_CHARS_TEXTO
        for texto in textos
    ):
        return "textos_invalidos"

    if not isinstance(corpo.get("consulta"), bool):
        return "consulta_invalida"
    if "index_fingerprint" in corpo and not isinstance(corpo["index_fingerprint"], str):
        return "fingerprint_invalido"
    return None


def _resolver_tenant(identificador: str) -> Tenant | None:
    """Resolve o tenant por UUID (o wrapper posterior usa a allowlist)."""
    try:
        chave = UUID(identificador)
    except (ValueError, AttributeError, TypeError):
        return None
    return Tenant.objects.filter(pk=chave).first()


def _resposta_indice_incompativel() -> JsonResponse:
    return JsonResponse({"erro": "indice_incompativel", "reindexacao_necessaria": True}, status=409)
