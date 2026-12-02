# TRACE: 008-alta-coesao-baixo-acoplamento | Middleware de aplicação para o TenantGatekeeper. | sha256:2c4eff73
"""Middleware de aplicação para o TenantGatekeeper."""

from .services.gatekeeper import TenantGatekeeperMiddleware  # noqa: F401
