# TRACE: 008-alta-coesao-baixo-acoplamento | Dreaming Celery task para memória agêntica. | sha256:pendente
"""Celery task de dreaming offline para memória agêntica.

O dreaming roda periodicamente (Celery beat, diário) para consolidar
memórias, corrigir notas, promover notas de alta confiança e expirar
notas antigas. Não compete com a execução de tarefas das sessões.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.utils import timezone

from memoria_agentica.models import ConfiguracaoMemoria, DreamingJob, MemoriaNota
from memoria_agentica.services.fachada import MemoriaService
from memoria_agentica.services.validadores_lcag import SymbolicValidator, ValidationResult
from billing_byok.services.roteador import RoteadorLLM

logger = logging.getLogger(__name__)

# Limite suave para não deixar dreaming preso (T126)
SOFT_TIME_LIMIT_S = 300

# Janela de transcripts para análise (últimos 7 dias)
JANELA_TRANSCRIPTS_DIAS = 7


def _tenant_de_agente_template(template) -> str | None:
    """Tenant de um AgentTemplate (via department)."""
    if template is None:
        return None
    departamento = getattr(template, "department", None)
    if departamento is not None:
        return str(departamento.tenant_id)
    return None


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    soft_time_limit=SOFT_TIME_LIMIT_S,
)
def dreaming_run(self, tenant_id: str | None = None):
    """Executa dreaming offline para um tenant ou todos os tenants ativos.

    Args:
        tenant_id: ID do tenant. Se None, processa todos os tenants com
                   ConfiguracaoMemoria.dreaming_habilitado=True.

    Returns:
        Dict com resumo da execução por tenant.
    """
    from multi_tenant.models import Tenant

    t_inicio = time.monotonic()
    resultados = {}

    # Determina quais tenants processar
    if tenant_id:
        try:
            tenant = Tenant.objects.get(pk=tenant_id, active_plan_status="ACTIVE")
            tenants = [tenant]
        except Tenant.DoesNotExist:
            logger.error("CELERY dreaming_run | tenant=%s nao encontrado.", tenant_id)
            return {"status": "FAILED", "motivo": "tenant_nao_encontrado"}
    else:
        # Processa apenas tenants com dreaming habilitado
        configs = ConfiguracaoMemoria.objects.filter(dreaming_habilitado=True).select_related(
            "tenant", "department", "agente", "usuario"
        )
        # Coleta tenants únicos com plano ativo
        tenants_ids = set()
        for cfg in configs:
            if cfg.tenant_id:
                tenants_ids.add(cfg.tenant_id)
        tenants = Tenant.objects.filter(pk__in=tenants_ids, active_plan_status="ACTIVE")

    for tenant in tenants:
        short_id = str(tenant.id)[:8]
        try:
            resultado = _executar_dreaming_tenant(tenant)
            resultados[str(tenant.id)] = resultado
            logger.info(
                "CELERY dreaming_run | tenant=%s status=%s notas=%s tokens=%s",
                short_id,
                resultado.get("status"),
                resultado.get("notas_criadas", 0),
                resultado.get("tokens_consumidos", 0),
            )
        except SoftTimeLimitExceeded:
            logger.error("CELERY dreaming_run | tenant=%s soft_time_limit esgotado.", short_id)
            resultados[str(tenant.id)] = {
                "status": "FAILED",
                "motivo": "tempo_limite_esgotado",
            }
        except Exception as exc:  # noqa: BLE001
            logger.error("CELERY dreaming_run | tenant=%s erro=%s", short_id, exc, exc_info=True)
            resultados[str(tenant.id)] = {
                "status": "FAILED",
                "motivo": str(exc),
            }

    duracao_ms = int((time.monotonic() - t_inicio) * 1000)
    logger.info(
        "CELERY dreaming_run FIM | tenants=%d duracao=%dms.",
        len(tenants),
        duracao_ms,
    )
    return {
        "status": "OK",
        "tenants_processados": len(tenants),
        "duracao_ms": duracao_ms,
        "resultados": resultados,
    }


def _executar_dreaming_tenant(tenant) -> dict:
    """Executa dreaming para um único tenant."""
    from django.db import transaction

    tenant_id = str(tenant.id)

    # Busca configuração de dreaming
    try:
        config = ConfiguracaoMemoria.objects.get(tenant=tenant, dreaming_habilitado=True)
    except ConfiguracaoMemoria.DoesNotExist:
        return {
            "status": "SKIPPED",
            "motivo": "dreaming_nao_habilitado",
        }

    # Cria DreamingJob
    job = DreamingJob.objects.create(
        tenant=tenant,
        departamento=getattr(config, "department", None),
        agente=getattr(config, "agente", None),
        status="rodando",
        iniciado_em=timezone.now(),
    )

    try:
        # Verifica orçamento de dreaming antes de executar (T038)
        orcamento_restante = config.dreaming_budget_tokens - job.tokens_consumidos
        if orcamento_restante <= 0:
            job.status = "falhou"
            job.erro = "orcamento_de_tokens_esgotado"
            job.concluido_em = timezone.now()
            job.save(update_fields=["status", "erro", "concluido_em"])
            return {
                "status": "SKIPPED",
                "motivo": "orcamento_de_tokens_esgotado",
                "budget_total": config.dreaming_budget_tokens,
                "budget_consumido": job.tokens_consumidos,
            }

        # Busca transcripts recentes (últimos 7 dias)
        from agente_runtime.models import AgentSession, AgentTraceEvent

        corte = timezone.now() - timedelta(days=JANELA_TRANSCRIPTS_DIAS)
        sessoes_recentes = AgentSession.objects.filter(
            employee__department__tenant_id=tenant_id,
            created_at__gte=corte,
        ).select_related("employee__department")

        transcripts = []
        for sessao in sessoes_recentes:
            eventos = AgentTraceEvent.objects.filter(session=sessao).order_by("created_at")
            if eventos.exists():
                transcript_texto = "\n".join(
                    f"[{e.created_at:%H:%M}] {e.tipo}: {e.detalhe}" for e in eventos if e.detalhe
                )
                if transcript_texto.strip():
                    transcripts.append(
                        {
                            "sessao_id": str(sessao.id),
                            "texto": transcript_texto[:5000],  # Limita tamanho
                        }
                    )

        job.sessoes_analisadas = len(transcripts)
        job.save(update_fields=["sessoes_analisadas"])

        # Busca notas existentes para contexto de validação
        notas_existentes = MemoriaNota.objects.filter(
            tenant=tenant,
            expirada=False,
        ).select_related("department", "agente", "usuario")

        notas_existentes_lista = [
            {
                "id": str(n.id),
                "conteudo": n.conteudo,
                "tipo": n.tipo,
                "confianca": n.confianca,
                "fonte": n.fonte,
            }
            for n in notas_existentes[:100]  # Limita para não sobrecarregar
        ]

        # Chama o LLM com prompt de dreaming
        # Nota: O LLM é chamado via billing_byok roteador para rastrear custo
        resultado_dreaming = _chamar_llm_dreaming(
            transcripts=transcripts,
            notas_existentes=notas_existentes_lista,
            tenant_id=tenant_id,
        )

        # Aplica mudanças propostas pelo dreaming
        notas_criadas = 0
        notas_corrigidas = 0
        notas_consolidadas = 0
        notas_promovidas = 0
        notas_expiradas = 0
        tokens_consumidos = 0

        mudancas = resultado_dreaming.get("mudancas", [])

        for mudanca in mudancas:
            tipo = mudanca.get("tipo")

            if tipo == "nova_nota":
                # Valida com validadores LCAG antes de criar (fail-closed)
                validador = SymbolicValidator()
                resultado_validacao = validador.verify(
                    texto=mudanca.get("conteudo", ""),
                    metadata={
                        "tipo": mudanca.get("tipo_nota", "fato"),
                        "confianca": mudanca.get("confianca", 0.5),
                        "fonte": "dreaming",
                    },
                )
                if resultado_validacao.status == "REJECTED":
                    logger.warning(
                        "Dreaming: nota rejeitada pelo validador LCAG: %s",
                        resultado_validacao.reason,
                    )
                    continue  # Pula esta nota, não cria

                # Cria nova nota semântica
                nota = MemoriaNota.objects.create(
                    tenant=tenant,
                    departamento=getattr(config, "department", None),
                    agente=getattr(config, "agente", None),
                    tipo=mudanca.get("tipo_nota", "fato"),
                    conteudo=mudanca.get("conteudo", ""),
                    confianca=mudanca.get("confianca", 0.5),
                    verificado=False,
                    tags=mudanca.get("tags", []),
                    fonte="dreaming",
                )
                notas_criadas += 1

            elif tipo == "corrigir_nota":
                # Corrige nota existente
                nota_id = mudanca.get("nota_id")
                try:
                    nota = MemoriaNota.objects.get(id=nota_id, tenant=tenant)
                    nota.conteudo = mudanca.get("conteudo", nota.conteudo)
                    nota.confianca = mudanca.get("confianca", nota.confianca)
                    nota.fonte = "dreaming"
                    nota.save()
                    notas_corrigidas += 1
                except MemoriaNota.DoesNotExist:
                    logger.warning("Nota %s nao encontrada para correcao.", nota_id)

            elif tipo == "consolidar_notas":
                # Consolida notas similares
                ids_antigos = mudanca.get("ids_antigos", [])
                novo_conteudo = mudanca.get("novo_conteudo", "")
                if ids_antigos and novo_conteudo:
                    # Marca antigos como expirados
                    MemoriaNota.objects.filter(id__in=ids_antigos, tenant=tenant).update(
                        expirada=True
                    )
                    # Cria nova nota consolidada
                    MemoriaNota.objects.create(
                        tenant=tenant,
                        departamento=getattr(config, "department", None),
                        agente=getattr(config, "agente", None),
                        tipo=mudanca.get("tipo_nota", "fato"),
                        conteudo=novo_conteudo,
                        confianca=mudanca.get("confianca", 0.5),
                        verificado=False,
                        tags=mudanca.get("tags", []),
                        fonte="dreaming",
                    )
                    notas_consolidadas += len(ids_antigos)

            elif tipo == "promover_nota":
                # Promove nota de alta confiança
                nota_id = mudanca.get("nota_id")
                try:
                    nota = MemoriaNota.objects.get(id=nota_id, tenant=tenant)
                    if nota.confianca >= 0.8 and nota.verificado:
                        # Promove: pode ser usada no system prompt
                        notas_promovidas += 1
                except MemoriaNota.DoesNotExist:
                    pass

            elif tipo == "expirar_nota":
                # Expira nota antiga
                nota_id = mudanca.get("nota_id")
                try:
                    nota = MemoriaNota.objects.get(id=nota_id, tenant=tenant)
                    nota.expirada = True
                    nota.save()
                    notas_expiradas += 1
                except MemoriaNota.DoesNotExist:
                    pass

        tokens_consumidos = resultado_dreaming.get("tokens_consumidos", 0)

        # Atualiza DreamingJob
        job.notas_criadas = notas_criadas
        job.notas_corrigidas = notas_corrigidas
        job.notas_consolidadas = notas_consolidadas
        job.notas_promovidas = notas_promovidas
        job.notas_expiradas = notas_expiradas
        job.tokens_consumidos = tokens_consumidos
        job.status = "concluido"
        job.concluido_em = timezone.now()
        job.save()

        # Revisão humana se configurado
        if config.dreaming_revisao_humana and mudancas:
            job.status = "aguardando_aprovacao"
            job.mudancas_propostas = mudancas
            job.save(update_fields=["status", "mudancas_propostas"])

        return {
            "status": "OK",
            "sessoes_analisadas": job.sessoes_analisadas,
            "notas_criadas": notas_criadas,
            "notas_corrigidas": notas_corrigidas,
            "notas_consolidadas": notas_consolidadas,
            "notas_promovidas": notas_promovidas,
            "notas_expiradas": notas_expiradas,
            "tokens_consumidos": tokens_consumidos,
            "job_id": str(job.id),
        }
    except Exception as exc:  # noqa: BLE001
        logger.error("Erro no dreaming para tenant %s: %s", tenant_id, exc)
        job.status = "falhou"
        job.erro = str(exc)
        job.concluido_em = timezone.now()
        job.save(update_fields=["status", "erro", "concluido_em"])
        return {
            "status": "FAILED",
            "motivo": str(exc),
        }


def _chamar_llm_dreaming(
    transcripts: list[dict],
    notas_existentes: list[dict],
    tenant_id: str,
) -> dict:
    """Chama o LLM com prompt de dreaming para gerar mudanças.

    Usa o roteador LLM do billing_byok para rastrear custo por tenant.
    """
    roteador = RoteadorLLM()

    # Monta o prompt de dreaming
    transcripts_texto = (
        "\n\n".join(
            f"--- Sessão {t['sessao_id']} ---\n{t['texto']}"
            for t in transcripts[:10]  # Limita a 10 sessões
        )
        if transcripts
        else "Nenhuma sessão recente."
    )

    notas_texto = (
        "\n".join(
            f"- [{n['tipo']}] {n['conteudo'][:200]} (confiança: {n['confianca']})"
            for n in notas_existentes[:20]
        )
        if notas_existentes
        else "Nenhuma nota existente."
    )

    prompt_dreaming = f"""Você é um processo de dreaming offline para consolidação de memória agêntica.

Analise as sessões recentes e as notas existentes para identificar:
1. Correções de notas existentes
2. Novas notas semânticas a criar
3. Consolidação de notas similares
4. Promoção de notas de alta confiança (>= 0.8)
5. Expiração de notas antigas e não verificadas

TRANSCRIPTS RECENTES (últimos 7 dias):
{transcripts_texto}

NOTAS EXISTENTES:
{notas_texto}

Retorne APENAS um JSON válido com a chave "mudancas" contendo uma lista de objetos.
Cada objeto deve ter: tipo (nova_nota, corrigir_nota, consolidar_notas, promover_nota, expirar_nota), 
e os campos relevantes para cada tipo.

Para nova_nota: tipo_nota, conteudo, confianca (0.0-1.0), tags
Para corrigir_nota: nota_id, conteudo, confianca
Para consolidar_notas: ids_antigos, novo_conteudo, confianca, tags
Para promover_nota: nota_id
Para expirar_nota: nota_id

Responda apenas com o JSON, sem texto adicional.
"""

    try:
        # Chama o roteador LLM para gerar o dreaming
        resposta = roteador.gerar_completacao(
            tenant_id=tenant_id,
            mensagens=[
                {
                    "role": "system",
                    "content": "Você é um especialista em consolidação de memória agêntica.",
                },
                {"role": "user", "content": prompt_dreaming},
            ],
            temperatura=0.3,
            max_tokens=2000,
        )

        texto_resposta = resposta.get("texto", "") or resposta.get("content", "")
        tokens_consumidos = resposta.get("tokens_consumidos", 0)

        # Tenta fazer parse do JSON
        import json as _json

        try:
            dados = _json.loads(texto_resposta)
        except _json.JSONDecodeError:
            logger.warning("Dreaming LLM retornou JSON invalido: %s", texto_resposta[:200])
            dados = {}

        if isinstance(dados, dict) and "mudancas" in dados:
            return {
                "mudancas": dados["mudancas"],
                "tokens_consumidos": tokens_consumidos,
            }
        return {
            "mudancas": [],
            "tokens_consumidos": tokens_consumidos,
        }

    except Exception as exc:  # noqa: BLE001
        logger.error("Erro ao chamar LLM para dreaming: %s", exc)
        return {
            "mudancas": [],
            "tokens_consumidos": 0,
        }
