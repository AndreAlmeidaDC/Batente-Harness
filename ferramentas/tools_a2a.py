# TRACE: 008-alta-coesao-baixo-acoplamento | Tool ''a2a_delegar'' — ponte entre o runtime do agente e o bridge A2A. | sha256:27defea6
"""Tool ``a2a_delegar`` — ponte entre o runtime do agente e o bridge A2A.

Resolve o Agent Card dentro do tenant do contexto, chama
:func:`a2a_hub.services.bridge.delegar_tarefa` (que aplica o guardrail da
Política de IA fail-closed e o filtro de egress) e devolve um contrato
compacto para o LLM.

A tool fica FORA de ``HARNESS_TOOLS``: delegar para um agente externo é
capacidade opcional e precisa estar na allowlist do agente (T131). O risco
é ``medio`` porque a categoria ``a2a`` é tratada como fonte externa.
"""

from __future__ import annotations

import logging
import uuid

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool

logger = logging.getLogger(__name__)

_CANDIDATOS_MAX = 5


class A2aDelegarSchema(BaseModel):
    """Argumentos da tool de delegação A2A."""

    agente: str = Field(
        description=(
            "Nome ou ID do agente A2A de destino. Use um nome da lista "
            "'Agentes A2A disponíveis' do seu system prompt."
        )
    )
    mensagem: str = Field(description="Tarefa ou pergunta a delegar, em texto claro.")
    timeout_s: int | None = Field(
        default=None,
        ge=1,
        le=300,
        description="Timeout em segundos (opcional; padrão configurado no Agent Card).",
    )


def _resolver_card(agente: str, tenant_id):
    """Resolve um Agent Card ativo do tenant por ID ou nome.

    Args:
        agente: ID (UUID) ou nome (exato ou parcial) do card.
        tenant_id: Tenant do contexto de execução (isolamento obrigatório).

    Returns:
        ``(card, "")`` quando resolve um único card; ``(None, motivo)`` caso
        contrário (vazio, inexistente, inativo, de outro tenant ou ambíguo).
    """
    from a2a_hub.models import A2aAgentCard

    alvo = (agente or "").strip()
    if not alvo:
        return None, "Informe o nome ou o ID do agente A2A de destino."

    base = A2aAgentCard.objects.filter(tenant_id=tenant_id, is_active=True)

    try:
        card = base.filter(pk=uuid.UUID(alvo)).first()
    except (ValueError, TypeError, AttributeError):
        card = None
    if card is not None:
        return card, ""

    # OPP-20261202: exato e parcial na MESMA consulta (antes eram 2 queries
    # quando o nome exato não batia). Exato continua com prioridade.
    from django.db.models import Case, IntegerField, Q, Value, When

    candidatos = list(
        base.filter(Q(nome__iexact=alvo) | Q(nome__icontains=alvo))
        .annotate(
            _prioridade=Case(
                When(nome__iexact=alvo, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        .order_by("_prioridade", "nome")[: _CANDIDATOS_MAX + 1]
    )
    if not candidatos:
        return None, f"Agente A2A '{alvo}' não encontrado no tenant (ou está inativo)."

    # Exato vence o parcial mesmo quando ambos vieram na mesma consulta.
    exatos = [c for c in candidatos if c.nome.casefold() == alvo.casefold()]
    if len(exatos) == 1:
        return exatos[0], ""
    if len(exatos) > 1:
        candidatos = exatos

    if len(candidatos) > 1:
        nomes = ", ".join(card.nome for card in candidatos[:_CANDIDATOS_MAX])
        return None, (
            f"Agente A2A ambíguo para '{alvo}'. Informe o ID do card. Candidatos: {nomes}."
        )
    return candidatos[0], ""


@registrar_tool(
    nome="a2a_delegar",
    descricao=(
        "Delega uma tarefa a outro agente via protocolo A2A (JSON-RPC 2.0) e devolve a "
        "resposta. Use quando a informação ou a capacidade estiver em um dos agentes da "
        "lista 'Agentes A2A disponíveis'."
    ),
    esquema=A2aDelegarSchema,
    categoria="a2a",
    requer_aprovacao=False,
)
def a2a_delegar(
    agente: str,
    mensagem: str,
    timeout_s: int | None = None,
    ctx: dict | None = None,
) -> dict:
    """Delega ``mensagem`` ao agente A2A resolvido dentro do tenant.

    Args:
        agente: Nome ou ID do Agent Card de destino.
        mensagem: Texto da tarefa a delegar.
        timeout_s: Timeout opcional em segundos (padrão vem do card).
        ctx: Contexto de execução do ToolBus (tenant/employee).

    Returns:
        Dict com ``agente``/``task_id``/``status``/``resposta``/``duracao_ms``
        ou ``erro`` (com o motivo). Nunca levanta exceção de negócio.
    """
    contexto = ctx or {}
    tenant_id = contexto.get("tenant_id")
    if not tenant_id:
        return {"erro": "Contexto sem tenant: delegação A2A bloqueada."}

    card, motivo = _resolver_card(agente, tenant_id)
    if card is None:
        return {"erro": motivo}

    employee = None
    employee_id = contexto.get("employee_id")
    if employee_id:
        from multi_tenant.models import Employee

        employee = Employee.objects.filter(pk=employee_id).first()

    # Import local: evita carregar httpx/Vault/filtro de egress no import do módulo.
    from a2a_hub.services.bridge import delegar_tarefa

    resposta = delegar_tarefa(card, mensagem, employee=employee, timeout_s=timeout_s)
    interno = resposta.get("resultado") or {}

    if "erro" in resposta:
        resultado = {
            "agente": card.nome,
            "erro": resposta["erro"],
            "duracao_ms": int(resposta.get("duracao_ms") or 0),
        }
        if interno:
            resultado["task_id"] = interno.get("task_id", "")
            resultado["status"] = interno.get("status", "")
            resultado["resposta"] = interno.get("content", "")
        return resultado

    return {
        "agente": card.nome,
        "task_id": interno.get("task_id", ""),
        "status": interno.get("status", ""),
        "resposta": interno.get("content", ""),
        "duracao_ms": int(resposta.get("duracao_ms") or 0),
    }


__all__ = ["A2aDelegarSchema", "a2a_delegar"]
