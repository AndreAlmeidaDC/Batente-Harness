# TRACE: 008-alta-coesao-baixo-acoplamento | Comando de migração idempotente da memória episódica legada. | sha256:c2de6a27
"""Comando de migração idempotente da memória episódica legada."""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from memoria_agentica.services.migracao_legado import MigracaoMemoriaLegadaService


class Command(BaseCommand):
    """Migra EpisodicMemory legada para MemoriaNota canônica."""

    help = "Migra memória episódica legada para MemoriaNota (idempotente, com relatório)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--employee-id", dest="employee_id", default="", help="ID do funcionário"
        )
        parser.add_argument("--tenant-id", dest="tenant_id", default="", help="ID do tenant")
        parser.add_argument("--dry-run", action="store_true", dest="dry_run", help="Apenas simula")
        parser.add_argument(
            "--all", action="store_true", dest="all_tenants", help="Migra todos os tenants"
        )

    def handle(self, *args, **options):
        svc = MigracaoMemoriaLegadaService()
        dry_run = bool(options.get("dry_run"))
        employee_id = (options.get("employee_id") or "").strip()
        tenant_id = (options.get("tenant_id") or "").strip()

        if employee_id:
            resultado = svc.migrar_employee(employee_id=employee_id, dry_run=dry_run)
        elif tenant_id:
            resultado = svc.migrar_tenant(tenant_id=tenant_id, dry_run=dry_run)
        else:
            resultado = svc.migrar_todos(dry_run=dry_run)

        self.stdout.write(self.style.SUCCESS(json.dumps(resultado, ensure_ascii=False, indent=2)))
