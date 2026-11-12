# TRACE: 008-alta-coesao-baixo-acoplamento | Management command: rotinas periódicas de conformidade LGPD + PL 2338. | sha256:93c640c1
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
        parser.add_argument(
            "--dias", type=int, default=None, help="Dias de retencao (padrao: settings)"
        )
        parser.add_argument(
            "--dias-auditoria",
            type=int,
            default=None,
            help="Dias da trilha de auditoria (padrao: settings)",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Apenas conta o que seria removido"
        )

    def handle(self, *args, **options):
        from django.conf import settings

        from multi_tenant.models import Tenant
        from observabilidade.compliance import anonymizar_logs, limpar_retidos
        from observabilidade.evals import classificar_risco_tenant

        dias = options["dias"] or settings.OBSERVABILIDADE_RETENCAO_TOTAL_DIAS
        tenant_id = options["tenant"]
        dry_run = options["dry_run"]

        tenants = (
            Tenant.objects.unscoped().filter(id=tenant_id)
            if tenant_id
            else Tenant.objects.unscoped().all()
        )

        total_removidos = 0
        for tenant in tenants:
            anon = anonymizar_logs(str(tenant.id), dias=dias)
            riscos = classificar_risco_tenant(tenant)
            # Retencao estritamente por tenant: nunca apaga dado de outro (T181).
            removidos = limpar_retidos(
                str(tenant.id),
                dias=dias,
                dias_auditoria=options["dias_auditoria"],
                dry_run=dry_run,
            )
            total_removidos += sum(removidos.values())
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{tenant.name}] anonimizados={anon} agentes_classificados={len(riscos)} "
                    f"retencao={removidos}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Retencao ({dias}d{' dry-run' if dry_run else ''}): "
                f"{total_removidos} registros no total"
            )
        )
