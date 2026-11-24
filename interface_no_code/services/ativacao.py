# TRACE: 008-alta-coesao-baixo-acoplamento | Cálculo e persistência da trilha de ativação da Empresa (etapas 1–6). | sha256:bdbef71e
# TRACE: S2-ativacao | Serviço da trilha de ativação da Empresa. | sha256:pending
"""Cálculo e persistência da trilha de ativação da Empresa (etapas 1–6)."""

from __future__ import annotations

from dataclasses import dataclass

from django.db import transaction

from interface_no_code.models import AtivacaoTrilhaEtapa, PoliticaIA


@dataclass(frozen=True)
class EtapaTrilha:
    numero: int
    slug: str
    titulo: str
    descricao: str
    obrigatoria: bool
    status: str  # concluida|em_andamento|pendente|pulada|bloqueada|proxima
    url: str | None = None
    cta: str | None = None
    pode_pular: bool = False


def _politica_ativa(tenant) -> PoliticaIA | None:
    return (
        PoliticaIA.objects.filter(tenant=tenant, ativo=True)
        .order_by("-versao", "-atualizado_em")
        .first()
    )


def _llm_conectado(tenant) -> bool:
    try:
        from billing_byok.models import TenantByokConfig, TenantModelConfig

        if TenantModelConfig.objects.filter(tenant=tenant, is_active=True).exists():
            return True
        qs = TenantByokConfig.objects.filter(tenant=tenant)
        return (
            qs.exclude(byok_api_key_vault_ref="").exists()
            or qs.exclude(platform_api_key_vault_ref="").exists()
        )
    except Exception:
        return False


def _tem_estrutura(tenant) -> bool:
    try:
        from multi_tenant.models import Department

        # além da base provisionada, considera estrutura se houver mais de um depto
        return Department.objects.filter(tenant=tenant).count() > 1
    except Exception:
        return False


def _tem_capacidades(tenant) -> bool:
    try:
        sinais = 0
        try:
            from rag.models import DocumentoRAG

            if DocumentoRAG.objects.filter(tenant=tenant).exists():
                sinais += 1
        except Exception:
            pass
        try:
            from mcp_hub.models import MCPConnector

            if MCPConnector.objects.filter(tenant=tenant, ativo=True).exists():
                sinais += 1
        except Exception:
            pass
        try:
            from ferramentas.models import RestToolConfig

            if RestToolConfig.objects.filter(tenant=tenant, ativo=True).exists():
                sinais += 1
        except Exception:
            pass
        try:
            from skills.models import AgentSkill

            if AgentSkill.objects.filter(agent_template__department__tenant=tenant).exists():
                sinais += 1
        except Exception:
            pass
        return sinais > 0
    except Exception:
        return False


def _tem_colaborador(tenant) -> bool:
    try:
        from agente_runtime.models import AgentTemplate

        qs = AgentTemplate.objects.filter(department__tenant=tenant)
        if hasattr(AgentTemplate, "life_status"):
            qs = qs.exclude(life_status__in=["RASCUNHO", "DESATIVADO"])
        return qs.exists()
    except Exception:
        return False


def _status_persistido(tenant) -> dict[int, str]:
    return {
        e.etapa: e.status
        for e in AtivacaoTrilhaEtapa.objects.filter(tenant=tenant, etapa__in=[2, 3, 4, 5])
    }


def _resolver_status(derivado_ok: bool, persistido: str | None, politica_ok: bool) -> str:
    if not politica_ok:
        return "bloqueada"
    if derivado_ok:
        return "concluida"
    if persistido == AtivacaoTrilhaEtapa.STATUS_PULADA:
        return "pulada"
    if persistido == AtivacaoTrilhaEtapa.STATUS_EM_ANDAMENTO:
        return "em_andamento"
    if persistido == AtivacaoTrilhaEtapa.STATUS_CONCLUIDA:
        return "concluida"
    return "pendente"


def obter_trilha(tenant) -> list[EtapaTrilha]:
    """Retorna as 6 etapas da trilha com status atual."""
    politica = _politica_ativa(tenant)
    politica_ok = politica is not None
    persistido = _status_persistido(tenant) if politica_ok else {}

    s1 = "concluida" if politica_ok else "em_andamento"
    s2 = _resolver_status(_llm_conectado(tenant), persistido.get(2), politica_ok)
    s3 = _resolver_status(_tem_estrutura(tenant), persistido.get(3), politica_ok)
    s4 = _resolver_status(_tem_capacidades(tenant), persistido.get(4), politica_ok)
    s5 = _resolver_status(_tem_colaborador(tenant), persistido.get(5), politica_ok)

    # etapa 6 derivada
    obrigatorias_ok = s1 == "concluida" and s5 in {
        "concluida",
        "pulada",
        "em_andamento",
        "pendente",
    }
    # "operar" pronto quando há valor mínimo (política + algum colaborador) ou tudo relevante ok
    if politica_ok and _tem_colaborador(tenant):
        s6 = "concluida"
    elif politica_ok and s2 in {"concluida", "em_andamento"}:
        s6 = "em_andamento"
    else:
        s6 = "pendente" if politica_ok else "bloqueada"

    etapas = [
        EtapaTrilha(
            1,
            "politica",
            "Política de IA",
            "Publicar a política da Empresa (obrigatório).",
            True,
            s1,
            "interface_no_code:politica_ia_detalhe",
            "Publicar política" if s1 != "concluida" else "Rever política",
            False,
        ),
        EtapaTrilha(
            2,
            "llm",
            "Conexão de IA",
            "Configurar provedor, chave e modelo padrão.",
            False,
            s2,
            "interface_no_code:llm_configs",
            "Configurar modelo",
            politica_ok,
        ),
        EtapaTrilha(
            3,
            "estrutura",
            "Estrutura (organograma)",
            "Montar áreas e equipe da Empresa.",
            False,
            s3,
            "interface_no_code:equipe_organograma",
            "Abrir organograma",
            politica_ok,
        ),
        EtapaTrilha(
            4,
            "capacidades",
            "Capacidades",
            "Conhecimento, MCP, ferramentas e skills (opcional).",
            False,
            s4,
            "interface_no_code:configuracoes",
            "Configurar capacidades",
            politica_ok,
        ),
        EtapaTrilha(
            5,
            "colaborador",
            "Primeiro colaborador",
            "Contratar um colaborador digital com perfil.",
            False,
            s5,
            "interface_no_code:criar_agente_wizard",
            "Contratar colaborador",
            politica_ok,
        ),
        EtapaTrilha(
            6,
            "operar",
            "Operar",
            "Usar a Empresa com prontidão contínua.",
            False,
            s6,
            "interface_no_code:home",
            "Ir para Início",
            False,
        ),
    ]

    # marcar próxima recomendada (primeira não concluída/pulada após política)
    marcou = False
    ajustadas = []
    for e in etapas:
        status = e.status
        if not marcou and politica_ok and status in {"pendente", "em_andamento"} and e.numero != 1:
            marcou = True
            # mantém status mas pode ser usado como "proxima" na UI
        ajustadas.append(e)
    return ajustadas


def resumo_trilha(tenant) -> dict:
    etapas = obter_trilha(tenant)
    concluidas = sum(1 for e in etapas if e.status == "concluida")
    puladas = sum(1 for e in etapas if e.status == "pulada")
    pendentes = [e for e in etapas if e.status in {"pendente", "em_andamento", "bloqueada"}]
    proxima = next((e for e in etapas if e.status in {"pendente", "em_andamento"}), etapas[-1])
    return {
        "etapas": etapas,
        "concluidas": concluidas,
        "puladas": puladas,
        "total": len(etapas),
        "proxima": proxima,
        "todas_concluidas_ou_puladas": all(
            e.status in {"concluida", "pulada"} for e in etapas if e.numero != 6
        ),
    }


@transaction.atomic
def definir_status_etapa(tenant, etapa: int, status: str) -> AtivacaoTrilhaEtapa:
    if etapa not in {2, 3, 4, 5}:
        raise ValueError("Apenas etapas 2–5 podem ser atualizadas manualmente.")
    if status not in {
        AtivacaoTrilhaEtapa.STATUS_PENDENTE,
        AtivacaoTrilhaEtapa.STATUS_EM_ANDAMENTO,
        AtivacaoTrilhaEtapa.STATUS_CONCLUIDA,
        AtivacaoTrilhaEtapa.STATUS_PULADA,
    }:
        raise ValueError("Status inválido.")
    obj, _ = AtivacaoTrilhaEtapa.objects.update_or_create(
        tenant=tenant,
        etapa=etapa,
        defaults={"status": status},
    )
    return obj
