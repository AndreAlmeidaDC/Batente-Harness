"""Compliance engine — LGPD + PL do Senado (PL 2338/2023).

Fornece funcoes para anonimizacao, exportacao, retencao e relatorios
de impacto de protecao de dados (DPIA).

Uso:
    from observabilidade.compliance import (
        anonymizar_logs,
        exportar_dados,
        limpar_retidos,
        gerar_dpia,
    )
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta

from django.utils import timezone

logger = logging.getLogger(__name__)


def anonymizar_logs(tenant_id: str, dias: int = 90) -> int:
    """Anonimiza dados pessoais dos logs (Art. 15 LGPD).

    Transforma employee_id em hash irreversivel e remove prompts.

    Args:
        tenant_id: ID do tenant
        dias: Só anonimiza registros mais antigos que este prazo (padrao: 90)

    Returns:
        Numero de registros anonimizados
    """
    from agente_runtime.models import AgentTraceEvent

    queryset = AgentTraceEvent.objects.filter(
        session__employee__department__tenant_id=tenant_id,
        created_at__lt=timezone.now() - timedelta(days=dias),
    )

    count = 0
    for evento in queryset:
        detalhe = evento.detalhe or {}
        alterado = False

        # Anonimizar employee_id
        if "employee_id" in detalhe:
            eid = detalhe.pop("employee_id")
            detalhe["employee_id_hash"] = hashlib.sha256(
                str(eid).encode()
            ).hexdigest()[:16]
            alterado = True

        # Anonimizar prompt
        if "prompt" in detalhe:
            detalhe["prompt"] = "[DADOS PESSOAIS REMOVIDOS]"
            alterado = True

        if alterado:
            evento.detalhe = detalhe
            evento.save(update_fields=["detalhe"])
            count += 1

    logger.info("Anonimizados %d registros para tenant %s", count, tenant_id)
    return count


def exportar_dados(tenant_id: str) -> dict:
    """Exporta todos os dados do tenant (Art. 18 LGPD).

    Args:
        tenant_id: ID do tenant

    Returns:
        Dict com todos os dados do tenant
    """
    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    return {
        "tenant_id": str(tenant_id),
        "data_exportacao": timezone.now().isoformat(),
        "trace_events": list(
            AgentTraceEvent.objects.filter(
                session__employee__department__tenant_id=tenant_id
            ).values(
                "id", "turn", "tipo", "no", "detalhe", "custo", "created_at"
            )
        ),
        "custos": list(
            CustoRecurso.objects.filter(tenant_id=tenant_id).values(
                "id",
                "momento",
                "recurso",
                "provedor",
                "modelo",
                "quantidade",
                "unidade",
                "custo",
                "created_at",
            )
        ),
    }


def limpar_retidos(dias: int = 90) -> int:
    """Remove dados alem do periodo de retencao.

    Args:
        dias: Periodo de retencao em dias (padrao: 90)

    Returns:
        Numero de registros eliminados
    """
    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    cutoff = timezone.now() - timedelta(days=dias)

    trace_count = AgentTraceEvent.objects.filter(created_at__lt=cutoff).delete()[0]
    custo_count = CustoRecurso.objects.filter(created_at__lt=cutoff).delete()[0]

    total = trace_count + custo_count
    logger.info(
        "Limpeza de retencao: %d registros eliminados (retidos %d+ dias)", total, dias
    )
    return total


def gerar_dpia(tenant_id: str) -> dict:
    """Gera Relatorio de Protecao de Dados (Art. 26 LGPD).

    Args:
        tenant_id: ID do tenant

    Returns:
        Dict com o DPIA completo
    """
    return {
        "identificacao_controlador": "Harness Base PME",
        "encarregado": "DPO (a definir)",
        "tenant_id": str(tenant_id),
        "descricao_processamento": "Observabilidade de decisoes IA via LLM",
        "finalidade": "Compliance, seguranca, controle de custo",
        "base_legal": "Legitimo interesse (Art. 7o, IX) + Obrigacao legal (Art. 7o, II)",
        "dados_coletados": [
            "Prompt de LLM (textos enviados ao modelo)",
            "Resposta do LLM (textos gerados pelo modelo)",
            "Reasoning/thinking do LLM (raciocinio interno)",
            "Tokens (quantidade, nao conteudo)",
            "Custo (valor em USD)",
            "Latencia (milissegundos)",
        ],
        "categorias_titulares": "Funcionarios do tenant",
        "medidas_seguranca": [
            "Tenant isolation (dados separados por empresa)",
            "Criptografia em transito (TLS)",
            "Acesso restrito (autenticacao + autorizacao)",
            "Audit trail imutavel",
            "Retencao configuravel",
        ],
        "riscos_identificados": [
            "Exposicao de prompts (MEDIO) -> Mitigacao: anonimizacao",
            "Custo excessivo (BAIXO) -> Mitigacao: limites por tenant",
            "Decisao errada (MEDIO) -> Mitigacao: evals automaticos",
        ],
        "risco_geral": "BAIXO",
        "data_geracao": timezone.now().isoformat(),
        "validade": "6 meses",
    }


def exportar_dados_json(tenant_id: str, caminho: str) -> str:
    """Exporta dados do tenant para arquivo JSON.

    Args:
        tenant_id: ID do tenant
        caminho: Caminho do arquivo de saida

    Returns:
        Caminho do arquivo criado
    """
    dados = exportar_dados(tenant_id)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2, default=str)
    logger.info("Dados exportados para %s", caminho)
    return caminho


def _detalhe_anonimizado(detalhe: dict) -> bool:
    """Verifica se o detalhe de um evento ja esta anonimizado.

    Considera anonimizado quando nao contem chaves sensiveis em claro:
    "employee_id" ou "prompt" com valor real.
    """
    if not isinstance(detalhe, dict):
        return True
    if "employee_id" in detalhe:
        return False
    prompt = detalhe.get("prompt")
    if prompt and prompt != "[DADOS PESSOAIS REMOVIDOS]":
        return False
    return True


def pct_logs_vencidos_anonimizados(tenant_id: str, dias: int = 90) -> float:
    """Proporcao de eventos vencidos (fora do prazo) ja anonimizados.

    Metrica LGPD correta: 1.0 quando nao ha dados sensiveis vencidos
    em claro. Banco sem registros vencidos e considerado conforme.

    Args:
        tenant_id: ID do tenant
        dias: Prazo a partir do qual o registro deve estar anonimizado

    Returns:
        Float entre 0.0 e 1.0
    """
    from agente_runtime.models import AgentTraceEvent

    vencidos = AgentTraceEvent.objects.filter(
        session__employee__department__tenant_id=tenant_id,
        created_at__lt=timezone.now() - timedelta(days=dias),
    )
    total = vencidos.count()
    if total == 0:
        return 1.0
    anonimizados = sum(
        1 for e in vencidos.iterator() if _detalhe_anonimizado(e.detalhe or {})
    )
    return anonimizados / total


def pct_dentro_retencao(tenant_id: str, dias: int = 90) -> float:
    """Proporcao de registros (traces + custos) dentro do prazo de retencao.

    Metrica LGPD correta: 1.0 quando nao existe nada mais antigo que a
    politica de retencao ainda armazenado.

    Args:
        tenant_id: ID do tenant
        dias: Periodo de retencao em dias

    Returns:
        Float entre 0.0 e 1.0
    """
    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    filtro_trace = AgentTraceEvent.objects.filter(
        session__employee__department__tenant_id=tenant_id
    )
    filtro_custo = CustoRecurso.objects.filter(tenant_id=tenant_id)

    total = filtro_trace.count() + filtro_custo.count()
    if total == 0:
        return 1.0

    cutoff = timezone.now() - timedelta(days=dias)
    dentro = (
        filtro_trace.filter(created_at__gte=cutoff).count()
        + filtro_custo.filter(created_at__gte=cutoff).count()
    )
    return dentro / total
