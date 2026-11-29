# TRACE: 008-alta-coesao-baixo-acoplamento | Provisionamento mínimo de um tenant (onboarding interno, T180). | sha256:b86c5fbf
"""Provisionamento mínimo de um tenant (onboarding interno, T180).

Um tenant novo precisa nascer **completo**: com plano de cobrança, um
departamento, um administrador e um nível de governança padrão. O caminho
do super admin criava tenant, departamento e usuário — e deixava o tenant
sem ``TenantByokConfig`` (billing, orçamento e BYOK sem destino) e sem
``GovernanceLevel`` (formulário de funcionários vazio, auditoria negada).
Este módulo é a fonte única do invariante; ``seed_demo`` e o portal do
super admin usam os dois.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.contrib.auth.models import User
from django.db import transaction

from billing_byok.models import TenantByokConfig
from billing_byok.services.planos import BillingPlan, plano_padrao
from multi_tenant.models import Department, Employee, GovernanceLevel, Tenant

NOME_DEPARTAMENTO_PADRAO = "Geral"
NOME_NIVEL_PADRAO = "Operador"

# Permissões do nível inicial: o essencial para operar agentes, sem abrir
# gestão de gente, billing ou departamentos (isso fica com o admin do tenant,
# via `Employee.is_tenant_admin`).
PERMISSOES_NIVEL_PADRAO: dict[str, bool] = {
    "pode_criar_agentes": True,
    "pode_gerenciar_departamentos": False,
    "pode_gerenciar_usuarios": False,
    "pode_executar_rotinas": True,
    "pode_ver_auditoria": True,
    "pode_gerenciar_billing": False,
}


@dataclass(frozen=True)
class TenantProvisionado:
    """Resultado do provisionamento: o que o chamador precisa revisar."""

    tenant: Tenant
    departamento: Department
    admin: Employee
    config: TenantByokConfig
    nivel_padrao: GovernanceLevel


@transaction.atomic
def provisionar_tenant(
    *,
    nome: str,
    admin_usuario: User,
    nome_departamento: str = NOME_DEPARTAMENTO_PADRAO,
    plano: BillingPlan | None = None,
    cnpj: str | None = None,
) -> TenantProvisionado:
    """Cria o tenant com o mínimo válido de dados de operação.

    Idempotente quanto ao nome do tenant apenas no departamento: o tenant em
    si é sempre novo (caller decide se já existe). Não grava chaves de API —
    a chave do tenant entra pelo Vault (BYOK), nunca no seed.

    Args:
        nome: razão social do tenant.
        admin_usuario: usuário Django que será o administrador principal.
        nome_departamento: nome do primeiro departamento.
        plano: plano de cobrança; quando ausente usa o plano padrão do catálogo.
        cnpj: CNPJ opcional; quando vazio ou None, grava NULL (permitido
            por unique=True + null=True: múltiplos tenants sem CNPJ
            coexistem sem violar a constraint).

    Returns:
        TenantProvisionado com tenant, departamento, admin, config e nível.

    Raises:
        ValueError: se ``nome`` ou ``admin_usuario`` vierem vazios.
    """
    if not nome or not nome.strip():
        raise ValueError("nome do tenant é obrigatório")
    if admin_usuario is None:
        raise ValueError("usuário administrador é obrigatório")

    cnpj_limpo = (cnpj or "").strip() or None

    tenant = Tenant.objects.create(
        name=nome.strip(),
        cnpj=cnpj_limpo,
        active_plan_status=Tenant.ACTIVE,
    )
    departamento, _ = Department.objects.get_or_create(
        tenant=tenant,
        name=nome_departamento,
        defaults={"kind": Department.KIND_DEPARTAMENTO},
    )
    admin = Employee.objects.create(
        user=admin_usuario,
        department=departamento,
        is_department_admin=True,
        is_tenant_admin=True,
    )
    nivel = GovernanceLevel.objects.create(
        tenant=tenant, name=NOME_NIVEL_PADRAO, **PERMISSOES_NIVEL_PADRAO
    )
    config = TenantByokConfig.objects.create(
        tenant=tenant,
        plan=plano if plano is not None else plano_padrao(),
    )
    return TenantProvisionado(
        tenant=tenant,
        departamento=departamento,
        admin=admin,
        config=config,
        nivel_padrao=nivel,
    )
