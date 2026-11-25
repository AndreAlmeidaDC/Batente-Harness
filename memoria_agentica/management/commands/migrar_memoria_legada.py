# TRACE: 008-alta-coesao-baixo-acoplamento | Comando de migração idempotente da memória episódica legada. | sha256:68fe9bf1
"""Comando de migração idempotente da memória episódica legada."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from memoria_agentica.services.migracao_legado import MigracaoMemoriaLegadaService


class Command(BaseCommand):
    """Migra EpisodicMemory legada para MemoriaNota canônica."""

    help = "Migra memória episódica legada para MemoriaNota (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--employee-id", dest="employee_id", default="", help="ID do funcionário"
        )

    def handle(self, *args, **options):
        svc = MigracaoMemoriaLegadaService()
        employee_id = (options.get("employee_id") or "").strip()
        if employee_id:
            resultado = svc.migrar_employee(employee_id=employee_id)
            self.stdout.write(self.style.SUCCESS(str(resultado)))
            return
        from multi_tenant.models import Employee

        total = {"criadas": 0, "ignoradas": 0, "funcionarios": 0}
        for emp in Employee.objects.all().only("id"):
            r = svc.migrar_employee(employee_id=str(emp.id))
            total["criadas"] += int(r.get("criadas", 0))
            total["ignoradas"] += int(r.get("ignoradas", 0))
            total["funcionarios"] += 1
        self.stdout.write(self.style.SUCCESS(str(total)))
