# TRACE: 008-alta-coesao-baixo-acoplamento | Migração idempotente da memória episódica legada para MemoriaNota. | sha256:b93ba346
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

    def migrar_employee(self, *, employee_id: str) -> dict[str, Any]:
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
        return {"criadas": criadas, "ignoradas": ignoradas, "employee_id": str(employee.id)}
