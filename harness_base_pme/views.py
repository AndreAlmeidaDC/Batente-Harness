# TRACE: 008-alta-coesao-baixo-acoplamento | Views de nível de projeto (fora dos apps de domínio). | sha256:5c8126f3
"""Views de nível de projeto (fora dos apps de domínio).

Concentram endpoints de operação que não pertencem a nenhum app: o
healthcheck consumido por Docker, orquestradores e balanceadores.
"""

import logging

from django.db import connections
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from harness_base_pme.versao import versao_atual

logger = logging.getLogger(__name__)


@require_GET
@never_cache
def modelos_disponiveis(request) -> JsonResponse:
    """Responde a descoberta de modelos OpenAI (``GET /v1/models``).

    Algumas bibliotecas cliente (OpenAI SDK, LangChain) fazem essa
    requisicao durante a inicializacao para listar modelos disponiveis.
    Como o Harness nao expoe um catalogo de modelos publico, devolvemos
    uma lista vazia no formato OpenAI para evitar 404 e poluicao de logs.

    Returns:
        ``200`` com ``{"object": "list", "data": []}`` no formato OpenAI.
    """
    return JsonResponse({"object": "list", "data": []})


@require_GET
@never_cache
def health(request) -> JsonResponse:
    """Verifica se a aplicação está apta a receber tráfego.

    Consulta ``SELECT 1`` no banco (única dependência síncrona crítica:
    sem ela nenhuma tela abre). Broker Celery, RAG e provedores externos
    são degradáveis e não derrubam o healthcheck.

    A resposta carrega a versão do release (T195), para que um deploy possa
    ser identificado por `curl` sem entrar no container.

    Returns:
        ``200`` com ``{"status": "ok", "versao": ...}`` quando o banco responde;
        ``503`` com ``{"status": "degraded"}`` quando falha.
    """
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Healthcheck falhou ao consultar o banco de dados.")
        return JsonResponse(
            {"status": "degraded", "versao": versao_atual(), "checks": {"database": "erro"}},
            status=503,
        )
    return JsonResponse({"status": "ok", "versao": versao_atual(), "checks": {"database": "ok"}})
