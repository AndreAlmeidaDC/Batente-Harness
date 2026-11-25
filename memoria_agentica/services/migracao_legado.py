# TRACE: 008-alta-coesao-baixo-acoplamento | Migração idempotente da memória episódica legada para MemoriaNota. | sha256:24276228
"""Migração idempotente da memória episódica legada para MemoriaNota.

Converte ``memoria.EpisodicMemory`` em notas canônicas com proveniência
``migracao_legado``, sem duplicar execuções anteriores.
"""

from __future__ import annotations

from typing import Any


class MigracaoMemoriaLegadaService:
    """Migra memórias legadas por funcionário de forma idempotente."""

    def _tag_legado(self, employee_id: str, key: str) -> str:
        return f"legado:episodica:{employee_id}:{key}"

    def migrar_employee(self, *, employee_id: str, dry_run: bool = False) -> dict[str, Any]:
        """Migra memórias episódicas de um funcionário para MemoriaNota."""
        from memoria.models import EpisodicMemory
        from memoria_agentica.models import MemoriaNota
        from multi_tenant.models import Employee

        try:
            employee = Employee.objects.select_related("department__tenant", "user").get(
                pk=employee_id
            )
        except Employee.DoesNotExist:
            return {"criadas": 0, "ignoradas": 0, "erro": "employee_nao_encontrado"}

        tenant = employee.department.tenant
        criadas = 0
        ignoradas = 0
        existentes = MemoriaNota.objects.filter(
            tenant=tenant, usuario=employee.user, fonte="migracao_legado"
        ).only("tags")
        tags_existentes = {tag for nota in existentes for tag in (nota.tags or [])}

        for memoria in EpisodicMemory.objects.filter(employee=employee).order_by("updated_at"):
            tag = self._tag_legado(str(employee.id), str(memoria.key))
            if tag in tags_existentes:
                ignoradas += 1
                continue
            valor = memoria.value
            if isinstance(valor, dict):
                texto_valor = "; ".join(f"{k}={v}" for k, v in valor.items())
            else:
                texto_valor = str(valor)
            conteudo = f"{memoria.key}: {texto_valor}".strip()
            if not dry_run:
                MemoriaNota.objects.create(
                    tenant=tenant,
                    department=employee.department,
                    usuario=employee.user,
                    tipo="fato",
                    conteudo=conteudo[:4000],
                    confianca=0.6,
                    verificado=False,
                    tags=[tag, "migracao_legado"],
                    fonte="migracao_legado",
                )
            criadas += 1
        return {
            "criadas": criadas,
            "ignoradas": ignoradas,
            "employee_id": str(employee.id),
            "dry_run": bool(dry_run),
        }

    def migrar_tenant(self, *, tenant_id: str, dry_run: bool = False) -> dict[str, Any]:
        """Migra todos os funcionários de um tenant com relatório."""
        from multi_tenant.models import Employee

        relatorio = {
            "tenant_id": str(tenant_id),
            "funcionarios": 0,
            "criadas": 0,
            "ignoradas": 0,
            "erros": [],
        }
        qs = Employee.objects.filter(department__tenant_id=tenant_id).only("id")
        for emp in qs:
            res = self.migrar_employee(employee_id=str(emp.id), dry_run=dry_run)
            relatorio["funcionarios"] += 1
            relatorio["criadas"] += int(res.get("criadas", 0))
            relatorio["ignoradas"] += int(res.get("ignoradas", 0))
            if res.get("erro"):
                relatorio["erros"].append({"employee_id": str(emp.id), "erro": res["erro"]})
        relatorio["dry_run"] = bool(dry_run)
        return relatorio

    def migrar_todos(self, *, dry_run: bool = False) -> dict[str, Any]:
        """Migra todos os tenants com relatório operacional por tenant."""
        from multi_tenant.models import Tenant

        relatorio: dict[str, Any] = {
            "tenants": {},
            "total_criadas": 0,
            "total_ignoradas": 0,
            "total_funcionarios": 0,
        }
        for tenant in Tenant.objects.all().only("id", "name"):
            r = self.migrar_tenant(tenant_id=str(tenant.id), dry_run=dry_run)
            r["tenant_name"] = tenant.name
            relatorio["tenants"][str(tenant.id)] = r
            relatorio["total_criadas"] += int(r.get("criadas", 0))
            relatorio["total_ignoradas"] += int(r.get("ignoradas", 0))
            relatorio["total_funcionarios"] += int(r.get("funcionarios", 0))
        relatorio["dry_run"] = bool(dry_run)
        return relatorio
