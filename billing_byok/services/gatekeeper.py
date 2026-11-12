# TRACE: 008-alta-coesao-baixo-acoplamento | Verifica tenant ativo | sha256:75c7bda5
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
    """Valida permissao de operacao de um tenant."""

    @staticmethod
    def pode_iniciar_sessao(tenant_id):
        """Retorna True se o tenant pode iniciar sessao.

        Verifica tenant ativo + orçamento mensal (T147: gasto real do mês
        contra ``max_monthly_budget``). Configuracao de LLM e validada
        durante a execucao da sessao (runtime).

        Args:
            tenant_id: UUID do tenant.

        Returns:
            ``True`` quando o tenant está ativo e dentro do orçamento.
        """
        try:
            tenant = Tenant.objects.get(pk=tenant_id)
        except Tenant.DoesNotExist:
            return False

        if not tenant.is_active():
            return False

        from billing_byok.services.orcamento import dentro_do_orcamento

        if not dentro_do_orcamento(tenant_id):
            logger.warning("Tenant %s bloqueado: orcamento mensal excedido (T147)", tenant_id)
            return False
        return True
