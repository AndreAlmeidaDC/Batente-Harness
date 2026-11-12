# TRACE: 008-alta-coesao-baixo-acoplamento | Matriz de papéis e capacidades da PME (T115). | sha256:fe26abb4
"""Matriz de papéis e capacidades da PME (T115).

Papéis (production-hardening §2.2):

- ``admin_pme`` — administrador da empresa (todos os departamentos).
- ``admin_matriz`` — administrador da matriz (matriz + filiais subordinadas).
- ``supervisor_filial`` — supervisor do próprio department (filial/departamento).
- ``funcionario`` — operação no próprio department.
- ``auditor`` — leitura de auditoria conforme ``GovernanceLevel``.

A matriz é **executável**: views e helpers devem chamar :func:`papel_do` e
:func:`pode` em vez de duplicar regras de ``is_tenant_admin``/``is_department_admin``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from multi_tenant.models import Department, Employee


class Papel(StrEnum):
    """Papel efetivo do employee no escopo da PME."""

    ADMIN_PME = "admin_pme"
    ADMIN_MATRIZ = "admin_matriz"
    SUPERVISOR_FILIAL = "supervisor_filial"
    FUNCIONARIO = "funcionario"
    AUDITOR = "auditor"


class Capacidade(StrEnum):
    """Capacidade nomeada (matriz de permissões)."""

    VER_TODOS_DEPARTAMENTOS = "ver_todos_departamentos"
    GERENCIAR_DEPARTAMENTOS = "gerenciar_departamentos"
    GERENCIAR_USUARIOS = "gerenciar_usuarios"
    GERENCIAR_BILLING = "gerenciar_billing"
    CRIAR_AGENTES = "criar_agentes"
    GERENCIAR_AGENTES_FILIAIS = "gerenciar_agentes_filiais"
    EXECUTAR_ROTINAS = "executar_rotinas"
    VER_AUDITORIA = "ver_auditoria"
    CHAT = "chat"
    APROVAR_INBOX = "aprovar_inbox"


@dataclass(frozen=True)
class RegraPapel:
    """Regra de um papel: capacidades fixas + escopo de department."""

    papel: Papel
    capacidades: frozenset[Capacidade]
    escopo: str  # "tenant" | "matriz+filiais" | "departamento"


# Matriz executável: papel -> capacidades + escopo.
MATRIZ_PAPEIS: dict[Papel, RegraPapel] = {
    Papel.ADMIN_PME: RegraPapel(
        papel=Papel.ADMIN_PME,
        capacidades=frozenset(Capacidade),
        escopo="tenant",
    ),
    Papel.ADMIN_MATRIZ: RegraPapel(
        papel=Papel.ADMIN_MATRIZ,
        capacidades=frozenset(
            {
                Capacidade.CHAT,
                Capacidade.CRIAR_AGENTES,
                Capacidade.GERENCIAR_AGENTES_FILIAIS,
                Capacidade.EXECUTAR_ROTINAS,
                Capacidade.APROVAR_INBOX,
                Capacidade.VER_AUDITORIA,
            }
        ),
        escopo="matriz+filiais",
    ),
    Papel.SUPERVISOR_FILIAL: RegraPapel(
        papel=Papel.SUPERVISOR_FILIAL,
        capacidades=frozenset(
            {
                Capacidade.CHAT,
                Capacidade.CRIAR_AGENTES,
                Capacidade.EXECUTAR_ROTINAS,
                Capacidade.APROVAR_INBOX,
                Capacidade.VER_AUDITORIA,
            }
        ),
        escopo="departamento",
    ),
    Papel.FUNCIONARIO: RegraPapel(
        papel=Papel.FUNCIONARIO,
        capacidades=frozenset({Capacidade.CHAT, Capacidade.APROVAR_INBOX}),
        escopo="departamento",
    ),
    Papel.AUDITOR: RegraPapel(
        papel=Papel.AUDITOR,
        capacidades=frozenset({Capacidade.CHAT, Capacidade.VER_AUDITORIA}),
        escopo="departamento",
    ),
}


def papel_do(employee: Employee | None) -> Papel | None:
    """Deriva o papel efetivo do employee (None se sem vínculo)."""
    if employee is None:
        return None
    if employee.is_tenant_admin:
        return Papel.ADMIN_PME
    if employee.is_department_admin:
        depto = employee.department
        if depto is not None and depto.e_matriz:
            return Papel.ADMIN_MATRIZ
        return Papel.SUPERVISOR_FILIAL
    nivel = getattr(employee, "governance_level", None)
    if nivel is not None and nivel.pode_ver_auditoria:
        return Papel.AUDITOR
    return Papel.FUNCIONARIO


def regra_do(employee: Employee | None) -> RegraPapel | None:
    """Retorna a regra da matriz para o employee."""
    papel = papel_do(employee)
    if papel is None:
        return None
    return MATRIZ_PAPEIS[papel]


def pode(employee: Employee | None, capacidade: Capacidade | str) -> bool:
    """True se o employee possui a capacidade na matriz de permissões."""
    regra = regra_do(employee)
    if regra is None:
        return False
    return Capacidade(capacidade) in regra.capacidades


def departments_no_escopo(employee: Employee | None) -> list[Department]:
    """Departamentos que o employee pode operar (matriz/filial/supervisor/funcionário)."""
    if employee is None:
        return []
    depto = employee.department
    if depto is None:
        return []
    papel = papel_do(employee)
    if papel == Papel.ADMIN_PME:
        from multi_tenant.models import Department

        return list(Department.objects.tenant(depto.tenant_id))
    if papel == Papel.ADMIN_MATRIZ:
        # Matriz + filiais apontadas para esta matriz
        filiais = list(depto.filiais.filter(tenant_id=depto.tenant_id))
        return [depto, *filiais]
    return [depto]
