# TRACE: 008-alta-coesao-baixo-acoplamento | Middlewares transversais do projeto (CSP de produção — item 25). | sha256:e9b5701c
"""Middlewares transversais do projeto (CSP de produção — item 25)."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import MiddlewareNotUsed


class CabecalhoCSPMiddleware:
    """Envia ``Content-Security-Policy`` quando ``settings.CSP`` está definida.

    Só o perfil de produção define ``CSP`` (``settings/_producao.py``); sem a
    constante o middleware se desliga no boot (``MiddlewareNotUsed``) e nenhum
    request passa por ele. ``setdefault`` preserva uma CSP já definida por view.
    """

    def __init__(self, get_response):
        if not getattr(settings, "CSP", None):
            raise MiddlewareNotUsed("CSP não configurada neste perfil de settings")
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", settings.CSP)
        return response
