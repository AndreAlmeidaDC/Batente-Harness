# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução de escopo de leitura/escrita de memória por tenant/dept/agente/usuario. | sha256:3ad5c739
# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução de escopo de memória. | sha256:pendente
"""Resolução de escopo de leitura/escrita de memória por tenant/dept/agente/usuario."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EscopoMemoria:
    """Escopo resolvido de memória."""

    tenant_id: str
    department_id: str | None = None
    agente_id: str | None = None
    usuario_id: str | None = None
    nivel: str = "tenant"  # tenant | department | agente | usuario


def resolver_escopo(contexto: dict) -> EscopoMemoria:
    """Resolve o escopo de memória a partir do contexto da sessão.

    Prioridade: usuario > agente > department > tenant.
    Retorna exatamente um nível de escopo.
    """
    tenant_id = contexto.get("tenant_id")
    if not tenant_id:
        raise ValueError("tenant_id é obrigatório no contexto de memória.")

    # Verifica se há configuração específica por usuário
    usuario_id = contexto.get("usuario_id")
    if usuario_id:
        return EscopoMemoria(
            tenant_id=tenant_id,
            departamento_id=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            usuario_id=usuario_id,
            nivel="usuario",
        )

    agente_id = contexto.get("agente_id")
    if agente_id:
        return EscopoMemoria(
            tenant_id=tenant_id,
            departamento_id=contexto.get("department_id"),
            agente_id=agente_id,
            nivel="agente",
        )

    department_id = contexto.get("department_id")
    if department_id:
        return EscopoMemoria(
            tenant_id=tenant_id,
            department_id=department_id,
            nivel="department",
        )

    return EscopoMemoria(
        tenant_id=tenant_id,
        nivel="tenant",
    )
