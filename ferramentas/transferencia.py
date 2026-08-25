"""Ferramenta de Transferência (HandoffTool) — transferência entre agentes.

Permite que um agente transfira a execução para outro agente do mesmo tenant,
criando uma sub-sessão com referência à sessão pai.

Registrada no ToolBus como 'transferencia'.
"""

import logging
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class EsquemaTransferencia(BaseModel):
    """Esquema de entrada da ferramenta de transferência."""

    destino: str = Field(description="Nome do agente destino")
    mensagem: str = Field(description="Mensagem para o agente destino")
    contexto: dict = Field(
        default_factory=dict,
        description="Contexto adicional para o agente destino",
    )


def executar_transferencia(
    destino: str,
    mensagem: str,
    contexto: dict,
    tenant_id: str,
    department_id: str,
    employee_id: str,
    sessao_pai_id: str | None = None,
) -> dict:
    """Executa transferência para outro agente.

    Cria uma sub-sessão com o agente destino e retorna o resultado.

    Args:
        destino: Nome do agente destino
        mensagem: Mensagem para o agente destino
        contexto: Contexto adicional
        tenant_id: ID do tenant (isolamento)
        department_id: ID do departamento
        employee_id: ID do employee que iniciou
        sessao_pai_id: ID da sessão pai (opcional)

    Returns:
        Dict com 'status' ('ok' ou 'erro') e 'resultado' ou 'erro'
    """
    from agente_runtime.models import AgentTemplate, AgentSession
    from multi_tenant.models import Tenant

    # Verificar isolamento por tenant
    try:
        agente_destino = AgentTemplate.objects.get(
            name=destino,
            department__tenant_id=tenant_id,
            is_active=True,
        )
    except AgentTemplate.DoesNotExist:
        return {
            "status": "erro",
            "erro": f"Agente '{destino}' não encontrado no tenant",
        }

    # Buscar sessão pai se fornecida
    sessao_pai = None
    if sessao_pai_id:
        try:
            sessao_pai = AgentSession.objects.get(
                id=sessao_pai_id,
                tenant_id=tenant_id,
            )
        except AgentSession.DoesNotExist:
            return {
                "status": "erro",
                "erro": "Sessão pai não encontrada",
            }

    # Criar sub-sessão
    from multi_tenant.models import Employee

    try:
        employee = Employee.objects.get(id=employee_id)
    except Employee.DoesNotExist:
        return {"status": "erro", "erro": "Employee não encontrado"}

    sub_sessao = AgentSession.objects.create(
        agent_template=agente_destino,
        employee=employee,
        parent=sessao_pai,
        state_data={"mensagem_inicial": mensagem, "contexto": contexto},
    )

    # Executar agente destino (simplificado — em produção usa ReactLoop)
    try:
        # Montar mensagens
        mensagens = [
            {"role": "user", "content": mensagem},
        ]
        if contexto:
            mensagens.insert(
                0,
                {
                    "role": "system",
                    "content": f"Contexto: {contexto}",
                },
            )

        # Chamar LLM via RoteadorLLM
        from billing_byok.services.roteador import RoteadorLLM as Roteador

        roteador = Roteador()
        resposta = roteador.chamar(
            tenant_id=tenant_id,
            messages=mensagens,
            max_tokens=agente_destino.max_tokens or 4096,
        )

        resultado_texto = resposta.get("resposta", "")

        # Atualizar sub-sessão
        sub_sessao.status = "COMPLETED"
        sub_sessao.state_data["resultado"] = resultado_texto
        sub_sessao.save(update_fields=["status", "state_data"])

        return {
            "status": "ok",
            "resultado": resultado_texto,
            "agente": destino,
            "sub_sessao_id": str(sub_sessao.id),
        }

    except Exception as e:
        logger.error(f"Erro ao executar transferência: {e}")
        sub_sessao.status = "FAILED"
        sub_sessao.save(update_fields=["status"])
        return {
            "status": "erro",
            "erro": str(e),
            "agente": destino,
            "sub_sessao_id": str(sub_sessao.id),
        }


def _registrar_no_toolbus():
    """Registra a ferramenta de transferência no ToolBus.

    Chamado na inicialização do app.
    """
    try:
        from ferramentas.toolbus import registrar_tool

        @registrar_tool(
            nome="transferencia",
            descricao="Transferir execução para outro agente do mesmo tenant",
            esquema=EsquemaTransferencia,
            categoria="builtin",
            requer_aprovacao=False,
            escopo=("tenant",),
        )
        def _executar(**kwargs):
            return executar_transferencia(**kwargs)

    except Exception:
        logger.debug("ToolBus indisponível — transferência não registrada")
