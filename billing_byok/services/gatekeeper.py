"""Gatekeeper de tenants e middleware de bloqueio.

Garante que apenas tenants com plano ativo e orçamento disponível possam
iniciar sessões. O middleware expõe o tenant resolvido na request.
"""

import logging

from django.utils.deprecation import MiddlewareMixin

from billing_byok.models import TenantByokConfig
from multi_tenant.models import Tenant

logger = logging.getLogger(__name__)


class TenantGatekeeperMiddleware(MiddlewareMixin):
    """Middleaware que resolve e valida o tenant a partir do usuário."""

    def process_request(self, request):
        request.tenant = None
        if not request.user.is_authenticated:
            return
        try:
            employee = getattr(request.user, "employee", None)
            if employee is not None:
                request.tenant = employee.department.tenant
        except Exception:  # pragma: no cover
            logger.exception("Falha ao resolver tenant na request.")


class Gatekeeper:
    """Valida permissão de operação de um tenant."""

    @staticmethod
    def pode_iniciar_sessao(tenant_id):
        """Retorna True se o tenant pode iniciar sessão."""
        try:
            config = TenantByokConfig.objects.get(tenant_id=tenant_id)
        except TenantByokConfig.DoesNotExist:
            return False
        return config.can_start_session()