"""Management command: rotinas periódicas de conformidade LGPD + PL 2338.

Uso:
    python manage.py compliance_run               # todos os tenants
    python manage.py compliance_run --tenant <id> # um tenant
    python manage.py compliance_run --dias 60     # retencao de 60 dias

Agendar diariamente (Task Scheduler / cron / Celery beat).
"""

import logging

from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Executa anonimizacao, retencao e classificacao de risco por tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", type=str, default=None, help="ID do tenant")
        parser.add_argument("--dias", type=int, default=90, help="Dias de retencao")

    def handle(self, *args, **options):
        from multi_tenant.models import Tenant
        from observabilidade.compliance import anonymizar_logs, limpar_retidos
        from observabilidade.evals import classificar_risco_tenant

        dias = options["dias"]
        tenant_id = options["tenant"]

        tenants = (
            Tenant.objects.filter(id=tenant_id) if tenant_id else Tenant.objects.all()
        )

        for tenant in tenants:
            anon = anonymizar_logs(str(tenant.id), dias=dias)
            riscos = classificar_risco_tenant(tenant)
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{tenant.name}] anonimizados={anon} agentes_classificados={len(riscos)}"
                )
            )

        removidos = limpar_retidos(dias=dias)
        self.stdout.write(
            self.style.SUCCESS(f"Retencao ({dias}d): {removidos} registros eliminados")
        )
