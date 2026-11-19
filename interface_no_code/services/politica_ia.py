# TRACE: 008-alta-coesao-baixo-acoplamento | Service da Política de IA: etapas do fluxo guiado, geração da minuta padrão, | sha256:f8a6f084
# TRACE: politica-ia | Service de orquestração da Política de IA por tenant | sha256:pendente
"""Service da Política de IA: etapas do fluxo guiado, geração da minuta padrão,
validação de provedores e verificação de conformidade (guardrails).

Princípio de menor privilégio: tudo começa desabilitado. O administrador do
tenant opta explicitamente por cada provedor, tool, categoria e ação.
"""

from __future__ import annotations

from typing import Any

from billing_byok.services.roteador import PROVEDORES_BYOK, PROVEDORES_PLATAFORMA

from interface_no_code.models import PoliticaIA

# Slugs válidos de provedores (BYOK + plataforma), usados para validar o flagbox.
PROVEDORES_VALIDOS = sorted(set(PROVEDORES_BYOK.keys()) | set(PROVEDORES_PLATAFORMA.keys()))

# Categorias de tools válidas.
CATEGORIAS_TOOLS_VALIDAS = (
    "leitura",
    "escrita",
    "exclusao",
    "rede_externa",
    "sistema",
)

# Categorias de MCP válidas (de mcp_hub.models.McpPreset.CATEGORIAS).
CATEGORIAS_MCP_VALIDAS = (
    "email",
    "docs",
    "messaging",
    "gestao",
    "code",
    "financeiro",
    "crm",
    "busca",
    "dados",
    "infra",
    "monitor",
    "fiscal",
    "juridico",
    "agro",
    "outros",
)

# Permissões de plugin válidas.
PERMISSOES_PLUGIN_VALIDAS = (
    "sandbox:execute",
    "network:egress",
    "fs:write",
)


def validar_provedores(slugs: list[str]) -> list[str]:
    """Valida que todos os slugs informados são provedores conhecidos.

    Retorna a lista normalizada (lowercase, sem vazios). Levanta ValueError se
    algum slug não for reconhecido.
    """
    normalizados = [s.strip().lower() for s in slugs if s.strip()]
    invalidos = [s for s in normalizados if s not in PROVEDORES_VALIDOS]
    if invalidos:
        raise ValueError(f"Provedores não reconhecidos: {', '.join(invalidos)}")
    return normalizados


def validar_categorias_tools(categorias: list[str]) -> list[str]:
    """Valida categorias de tools."""
    normalizados = [c.strip().lower() for c in categorias if c.strip()]
    invalidos = [c for c in normalizados if c not in CATEGORIAS_TOOLS_VALIDAS]
    if invalidos:
        raise ValueError(f"Categorias de tools inválidas: {', '.join(invalidos)}")
    return normalizados


def validar_tools_nativas(nomes: list[str]) -> list[str]:
    """Valida que todos os nomes informados são ferramentas nativas registradas.

    Retorna a lista normalizada (lowercase, sem vazios). Levanta ValueError se
    algum nome não for uma tool nativa conhecida.
    """
    from ferramentas.toolbus import listar_ferramentas

    nomes_validos = {t.nome.lower() for t in listar_ferramentas() if t.categoria == "nativo"}
    normalizados = [n.strip().lower() for n in nomes if n.strip()]
    invalidos = [n for n in normalizados if n not in nomes_validos]
    if invalidos:
        raise ValueError(f"Tools nativas não reconhecidas: {', '.join(invalidos)}")
    return normalizados


def validar_permissoes_plugin(permissoes: list[str]) -> list[str]:
    """Valida permissões de plugin."""
    normalizados = [p.strip().lower() for p in permissoes if p.strip()]
    invalidos = [p for p in normalizados if p not in PERMISSOES_PLUGIN_VALIDAS]
    if invalidos:
        raise ValueError(f"Permissões de plugin inválidas: {', '.join(invalidos)}")
    return normalizados


def validar_categorias_mcp(categorias: list[str]) -> list[str]:
    """Valida categorias de MCP."""
    normalizados = [c.strip().lower() for c in categorias if c.strip()]
    invalidos = [c for c in normalizados if c not in CATEGORIAS_MCP_VALIDAS]
    if invalidos:
        raise ValueError(f"Categorias de MCP inválidas: {', '.join(invalidos)}")
    return normalizados


def validar_mcp_presets(ids_preset: list[str]) -> list[str]:
    """Valida que todos os IDs de preset MCP informados existem no catálogo global.

    Retorna a lista normalizada (sem vazios). Levanta ValueError se algum ID
    não for reconhecido.
    """
    from mcp_hub.models import McpPreset

    normalizados = [p.strip() for p in ids_preset if p.strip()]
    if not normalizados:
        return []
    existentes = set(McpPreset.objects.filter(id__in=normalizados).values_list("id", flat=True))
    invalidos = [p for p in normalizados if p not in existentes]
    if invalidos:
        raise ValueError(f"Presets MCP não reconhecidos: {', '.join(invalidos)}")
    return normalizados


def politica_ativa_ou_erro(tenant_id) -> PoliticaIA | None:
    """Retorna a política ativa do tenant ou None se não existir."""
    try:
        return PoliticaIA.objects.get(tenant_id=tenant_id, ativo=True)
    except PoliticaIA.DoesNotExist:
        return None


def gerar_minuta(tenant_nome: str, politica: PoliticaIA) -> str:
    """Gera a minuta padrão da política a partir das seleções do admin.

    Não usa LLM: é um template preenchido com as flags, garantindo
    rastreabilidade e conformidade com ISO 42001 / PL 2338 / LGPD.
    """

    def lista_ou(valor: list[str], texto_vazio: str) -> str:
        return ", ".join(valor) if valor else texto_vazio

    return f"""# Política de IA — Tenant: {tenant_nome}

**Versão:** {politica.versao}  
**Status:** {{"Ativa" if politica.ativo else "Rascunho"}}  
**Última atualização:** {politica.atualizado_em.strftime("%d/%m/%Y %H:%M") if politica.atualizado_em else "-"}  
**Princípio:** Menor privilégio — nenhum recurso está liberado por padrão.

## 1. Propósito e Conformidade

Esta política estabelece as regras de uso de inteligência artificial, modelos
de linguagem (LLM) e agentes autônomos dentro do ambiente Batente do
tenant {tenant_nome}. Está alinhada aos princípios de:

- **LGPD** (Lei Geral de Proteção de Dados)
- **PL 2338/2023** (Brasil — Inteligência Artificial), nível de risco: {politica.nivel_risco_pl2338}
- **ISO/IEC 42001** (Sistema de Gestão de IA): {{"alinhado" if politica.iso_42001_alinhado else "não alinhado"}}

Nenhum recurso está liberado por padrão. O administrador do tenant opta
explicitamente por cada provedor, tool, categoria e ação.

## 2. Provedores de LLM Autorizados

Apenas os provedores listados abaixo podem receber processamento externo.
Modelos específicos não são restritos individualmente; cabe ao provedor
garantir conformidade.

{lista_ou(politica.provedores_lista, "Nenhum provedor autorizado (fail-closed).")}

## 3. Tools e Capacidades dos Agentes

### 3.1 Categorias permitidas
{lista_ou(politica.categorias_tools_lista, "Nenhuma categoria de tool autorizada.")}

### 3.2 Tools proibidas (lista nominal)
{lista_ou(politica.tools_proibidas_lista, "Nenhuma tool expressamente proibida.")}

> Em caso de conflito entre permissão e proibição, a proibição prevalece.

## 4. Isolamento e Execução

- Micro VM obrigatória: {{"Sim" if politica.micro_vm_obrigatorio else "Não"}}
- Execução isolada: {{"Sim" if politica.execucao_isolada else "Não"}}
- Rede externa permitida para tools do agente: {{"Sim" if politica.rede_externa_permitida else "Não"}}

## 5. Autonomia e Aprovação Humana

- Nível de autonomia: {politica.get_autonomia_nivel_display()}
- Requer aprovação humana para ações mutáveis: {{"Sim" if politica.requer_aprovacao_mutacao else "Não"}}

## 6. Dados Pessoais e Privacidade (LGPD)

- Envio de dados sensíveis para provedores externos: {{"Permitido" if politica.dados_sensiveis_externo_permitido else "Não permitido"}}
- Anonimização obrigatória: {{"Sim" if politica.anonimizacao_obrigatoria else "Não"}}
- Retenção de logs e sessões: {politica.retencao_dias} dias

## 7. A2A (Agent-to-Agent)

- Habilitado: {{"Sim" if politica.a2a_habilitado else "Não"}}
- Autenticação obrigatória: {{"Sim" if politica.a2a_autenticacao_obrigatoria else "Não"}}
- Circuit breaker obrigatório: {{"Sim" if politica.a2a_circuit_breaker_obrigatorio else "Não"}}
- Delegação de dados sensíveis via A2A: {{"Sim" if politica.a2a_delegacao_dados_sensiveis_permitida else "Não"}}
- Endpoints permitidos: {lista_ou(politica.a2a_endpoints_lista, "Nenhum")}

## 8. Plugins

- Habilitados: {{"Sim" if politica.plugin_habilitado else "Não"}}
- Classificação máxima de segurança: {politica.get_plugin_classificacao_maxima_display()}
- Checksum SHA-256 obrigatório: {{"Sim" if politica.plugin_checksum_obrigatorio else "Não"}}
- Permissões permitidas: {lista_ou(politica.plugin_permissoes_lista, "Nenhuma")}

## 9. Skills

- Skills customizadas habilitadas: {{"Sim" if politica.skill_habilitada else "Não"}}
- Scan estático de SKILL.md obrigatório: {{"Sim" if politica.skill_scan_estatico_obrigatorio else "Não"}}
- Dependências aprovadas: {lista_ou(politica.skill_dependencias_lista, "Nenhuma")}
- Apenas skills do sistema acessam recursos sensíveis: {{"Sim" if politica.skill_apenas_sistema_sensivel else "Não"}}

## 10. MCPs (Conectores Externos)

- Conexões MCP habilitadas: {{"Sim" if politica.mcp_habilitado else "Não"}}
- Categorias permitidas: {lista_ou(politica.mcp_categorias_lista, "Nenhuma categoria de MCP autorizada.")}
- Presets MCP permitidos: {lista_ou([str(p) for p in politica.mcp_presets_permitidos_lista], "Nenhum preset MCP autorizado (fail-closed).")}
- Presets MCP proibidos: {lista_ou([str(p) for p in politica.mcp_presets_proibidos_lista], "Nenhum preset MCP expressamente proibido.")}

> Em caso de conflito entre permissão e proibição de preset, a proibição prevalece.

## 11. Auditoria e Revisão

- Auditoria obrigatória: {{"Sim" if politica.auditoria_obrigatoria else "Não"}}
- Revisão periódica da política: a cada {politica.revisao_periodica_dias} dias

## 11. Aplicação Técnica (Guardrails)

Esta política é aplicada automaticamente em tempo real pelos guardrails do
Batente:

1. Bloqueio de provedores de LLM não listados na seção 2.
2. Bloqueio de tools em categorias não autorizadas ou na lista nominal proibida.
3. Ativação de micro VM quando configurado.
4. Pausa para aprovação humana em ações mutáveis, quando exigido.
5. Bloqueio de envio de dados sensíveis para provedores externos, quando não permitido.
6. Bloqueio de conexões A2A não autenticadas ou endpoints não permitidos.
7. Bloqueio de plugins acima da classificação máxima ou sem checksum de integridade.
8. Bloqueio de skills com padrões perigosos ou dependências não aprovadas.

Todas as decisões de bloqueio ou liberação são registradas para fins de
auditoria e rastreabilidade.

---
*Documento gerado pelo módulo de Política de IA do Batente. Não editar
manualmente; alterações devem ser feitas pela interface de configuração do tenant.*
"""


def dados_para_estado(politica: PoliticaIA | None) -> dict[str, Any]:
    """Devolve o dicionário da política para injeção no state_data do grafo.

    Retorna dicionário vazio (fail-closed) se não houver política ativa.
    """
    if politica is None:
        return {}
    return politica.to_dict()


def criar_rascunho(tenant_id, usuario=None) -> PoliticaIA:
    """Cria um rascunho de política para o tenant (ativa=False).

    Se já existir uma versão ativa, o novo rascunho recebe versao + 1.
    """
    ultima = PoliticaIA.objects.filter(tenant_id=tenant_id).order_by("-versao").first()
    proxima_versao = (ultima.versao + 1) if ultima else 1

    return PoliticaIA.objects.create(
        tenant_id=tenant_id,
        versao=proxima_versao,
        ativo=False,
        atualizado_por=usuario,
    )


def publicar(politica: PoliticaIA, usuario=None) -> PoliticaIA:
    """Marca a política como ativa, desativando versões anteriores do tenant."""
    PoliticaIA.objects.filter(tenant=politica.tenant, ativo=True).update(ativo=False)
    politica.ativo = True
    politica.atualizado_por = usuario
    politica.save()
    return politica


def secoes_obrigatorias_preenchidas(politica: PoliticaIA) -> tuple[bool, list[str]]:
    """Verifica se as seções obrigatórias da política estão preenchidas.

    Retorna ``(ok, faltando)``. Quando ``ok`` é False, ``faltando`` lista
    os nomes das seções obrigatórias ainda vazias. A publicação só é
    liberada quando todas as obrigatórias estão preenchidas.

    Seções obrigatórias:
    - provedores_permitidos (sem provedor = fail-closed total)
    - categorias_tools_permitidas (sem categoria = fail-closed total)

    Seções opcionais (podem ficar vazias):
    - tools_proibidas, tools_nativas_permitidas
    - micro_vm_obrigatorio, execucao_isolada, rede_externa_permitida
    - autonomia_nivel, requer_aprovacao_mutacao
    - dados_sensiveis_externo_permitido, anonimizacao_obrigatoria, retencao_dias
    - a2a_*, plugin_*, skill_*, mcp_*
    """
    faltando: list[str] = []

    provedores = politica.provedores_lista if hasattr(politica, "provedores_lista") else []
    categorias = (
        politica.categorias_tools_lista if hasattr(politica, "categorias_tools_lista") else []
    )

    if not provedores:
        faltando.append("Provedores de LLM (pelo menos um é obrigatório)")
    if not categorias:
        faltando.append("Categorias de tools (pelo menos uma é obrigatória)")

    return (len(faltando) == 0, faltando)
