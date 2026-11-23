# TRACE: 008-alta-coesao-baixo-acoplamento | Runtime Multi-Agente — executor sequencial de workflows. | sha256:327126af
"""Runtime Multi-Agente — executor sequencial de workflows.

Executa uma sequência de agentes (WorkflowAgent) em ordem definida,
compartilhando estado entre eles e suportando rollback em falha.

Uso:
    runtime = RuntimeMultiAgente()
    resultado = runtime.executar(
        workflow_id="uuid",
        mensagem_inicial="Pesquise sobre IA",
        tenant_id="uuid",
        employee_id="uuid",
    )
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


class RuntimeMultiAgente:
    """Executor sequencial de workflows multi-agente.

    Cada agente é executado em ordem, com estado compartilhado.
    Se um agente falha, a execução para e retorna erro.
    """

    def executar(
        self,
        workflow_id: str,
        mensagem_inicial: str,
        tenant_id: str,
        employee_id: str,
    ) -> dict:
        """Executa um workflow multi-agente.

        Args:
            workflow_id: ID do AgentWorkflow
            mensagem_inicial: Mensagem para o primeiro agente
            tenant_id: ID do tenant
            employee_id: ID do employee

        Returns:
            Dict com 'status', 'resultados' e metadados
        """
        from agente_runtime.models import AgentWorkflow, WorkflowAgent

        # Buscar workflow
        try:
            workflow = AgentWorkflow.objects.get(
                id=workflow_id,
                tenant_id=tenant_id,
                is_active=True,
            )
        except AgentWorkflow.DoesNotExist:
            return {
                "status": "erro",
                "erro": f"Workflow '{workflow_id}' não encontrado",
            }

        # Buscar agentes em ordem
        agentes = (
            WorkflowAgent.objects.filter(
                workflow=workflow,
            )
            .select_related("template")
            .order_by("ordem")
        )

        if not agentes.exists():
            return {
                "status": "erro",
                "erro": "Workflow sem agentes configurados",
            }

        # Estado compartilhado
        estado = {
            "mensagem_inicial": mensagem_inicial,
            "resultados": {},
            "contexto": {},
        }

        resultados = []

        # Executar cada agente sequencialmente
        for wa in agentes:
            resultado = self._executar_agente(
                workflow_agent=wa,
                estado=estado,
                tenant_id=tenant_id,
                employee_id=employee_id,
            )

            resultados.append(
                {
                    "agente": wa.template.name,
                    "papel": wa.papel,
                    "ordem": wa.ordem,
                    "resultado": resultado,
                }
            )

            if resultado.get("status") == "erro":
                return {
                    "status": "erro",
                    "erro": f"Agente '{wa.template.name}' falhou: {resultado.get('erro')}",
                    "resultados": resultados,
                    "rollback_desde": wa.ordem,
                }

            # Atualizar estado para próximo agente
            estado["resultados"][f"passo_{wa.ordem}"] = resultado
            estado["contexto"]["ultimo_resultado"] = resultado.get("resultado", "")

        return {
            "status": "ok",
            "resultados": resultados,
            "resultado_final": resultados[-1]["resultado"] if resultados else None,
        }

    def _executar_agente(
        self,
        workflow_agent,
        estado: dict,
        tenant_id: str,
        employee_id: str,
    ) -> dict:
        """Executa um agente individual.

        Args:
            workflow_agent: Instância de WorkflowAgent
            estado: Estado compartilhado do workflow
            tenant_id: ID do tenant
            employee_id: ID do employee

        Returns:
            Dict com resultado da execução
        """
        from billing_byok.services.roteador import RoteadorLLM

        template = workflow_agent.template

        # Montar mensagem baseada no estado
        if workflow_agent.ordem == 1:
            mensagem = estado["mensagem_inicial"]
        else:
            ultimo = estado.get("contexto", {}).get("ultimo_resultado", "")
            mensagem = f"Resultado anterior: {ultimo}\n\nSua tarefa: {estado['mensagem_inicial']}"

        # Adicionar contexto do workflow
        if workflow_agent.config:
            for chave, valor in workflow_agent.config.items():
                mensagem += f"\n{chave}: {valor}"

        try:
            # Chamar LLM
            roteador = RoteadorLLM()
            resposta = roteador.chamar(
                tenant_id=tenant_id,
                messages=[{"role": "user", "content": mensagem}],
                max_tokens=template.max_tokens or 4096,
                hyperparameters=template.hiperparametros,
            )

            return {
                "status": "ok",
                "resultado": resposta.get("resposta", ""),
                "modelo": resposta.get("modelo_usado", ""),
            }

        except Exception as e:
            logger.error(f"Erro ao executar agente {template.name}: {e}")
            return {
                "status": "erro",
                "erro": str(e),
            }
