# TRACE: 008-alta-coesao-baixo-acoplamento | Instrumentacao OpenTelemetry + OpenInference para observabilidade LLM. | sha256:328ec0a0
"""Instrumentacao OpenTelemetry + OpenInference para observabilidade LLM.

Configura o tracing automatico para chamadas LLM via LangChain
(BeeAIInstrumentor) e exporta spans para Arize Phoenix via OTLP.

Uso:
    from observabilidade.instrumentador import instrumentar
    instrumentar()  # Chamar uma vez na inicializacao do Django
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from django.conf import settings

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

_instrumentado = False


def instrumentar() -> None:
    """Configura OpenTelemetry e instrumenta LangChain automaticamente.

    Idempotente: chamar multiplas vezes nao causa efeito colateral.
    """
    global _instrumentado  # noqa: PLW0603
    if _instrumentado:
        return

    if not getattr(settings, "OTEL_HABILITADO", False):
        logger.debug("OpenTelemetry desabilitado via OTEL_HABILITADO=false")
        return

    try:
        from opentelemetry import trace as trace_api
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.sdk import trace as trace_sdk
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    except ImportError:
        logger.warning("opentelemetry nao instalado — observabilidade desabilitada")
        return

    endpoint = getattr(
        settings, "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://localhost:4318/v1/traces"
    )
    service_name = getattr(settings, "OTEL_SERVICE_NAME", "harness-base-pme")

    resource = Resource(attributes={"service.name": service_name})
    tracer_provider = trace_sdk.TracerProvider(resource=resource)
    tracer_provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint)))
    trace_api.set_tracer_provider(tracer_provider)

    _instrumentar_langchain()
    _instrumentado = True
    logger.info("OpenTelemetry instrumentado — endpoint=%s", endpoint)


def _instrumentar_langchain() -> None:
    """Instrumenta LangChain via OpenInference BeeAI."""
    try:
        from openinference.instrumentation.beeai import BeeAIInstrumentor

        BeeAIInstrumentor().instrument()
        logger.debug("BeeAIInstrumentor ativo")
    except ImportError:
        logger.debug("openinference-instrumentation-beeai nao instalado — skip BeeAI")


def obter_tracer():
    """Retorna o tracer do OpenTelemetry."""
    try:
        from opentelemetry import trace

        return trace.get_tracer("harness-base-pme")
    except Exception:
        return None
