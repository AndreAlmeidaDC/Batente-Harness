"""Gatekeeper de tenants e middleware de bloqueio.

Garante que apenas tenants com configuração válida possam iniciar sessões.
O middleware expõe o tenant resolvido na request.
"""

import logging

from django.utils.deprecation import MiddlewareMixin

from billing_byok.models import TenantByokConfig, TenantModelConfig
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
        """Retorna True se o tenant pode iniciar sessão.

        Critérios (qualquer um satisfaz):
        - TenantModelConfig ativo com api_key configurada, OU
        - TenantByokConfig com chave configurada.
        Em ambos os casos o tenant precisa estar ativo.
        """
        try:
            tenant = Tenant.objects.get(pk=tenant_id)
        except Tenant.DoesNotExist:
            return False

        if not tenant.is_active():
            return False

        tem_modelo = TenantModelConfig.objects.filter(
            tenant_id=tenant_id, is_active=True, api_key_vault_ref__gt=""
        ).exists()
        if tem_modelo:
            return True

        try:
            byok = TenantByokConfig.objects.get(tenant_id=tenant_id)
        except TenantByokConfig.DoesNotExist:
            return False

        return bool(byok.api_key_vault_ref or byok.platform_api_key_vault_ref)
