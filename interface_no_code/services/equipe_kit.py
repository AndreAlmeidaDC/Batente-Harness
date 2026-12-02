# TRACE: 008-alta-coesao-baixo-acoplamento | `aplicar_kit_harness()` — injeta tools + flags | sha256:20d480ea
"""Serviço de aplicação do Kit Harness em Colaboradores Digitais.

O Kit Harness garante que todo agente criado pela interface PME herde:
  - Ferramentas de verificação pós-tool (Fase 7.11)
  - Validação LLM-as-Judge (Fase 7.10)
  - Flags de auditoria LGPD / PL 2338 no spec_json
  - Observabilidade nativa (métricas automáticas)

Este módulo é o único ponto de injeção desses controles, garantindo
alto grau de coesão e baixo acoplamento com as views e serviços externos.
"""

from agente_runtime.models import AgentTemplate

# Ferramentas mínimas obrigatórias de qualquer Colaborador Digital
KIT_TOOLS = ["verificacao_execucao", "llm_as_judge"]

# Campos do spec_json que sinalizam conformidade ao runtime
KIT_SPEC_FLAGS = {
    "auditoria_lgpd": True,  # LGPD + PL 2338/2023
    "observabilidade_metrics": True,  # Metricas de tokens e risco automaticas
    "kit_harness_aplicado": True,  # Flag de rastreabilidade do Kit
}


def aplicar_kit_harness(agente: AgentTemplate) -> None:
    """Aplica o Kit Harness ao AgentTemplate de forma idempotente.

    Injeta as tools obrigatórias na tool_allowlist e atualiza o spec_json
    com as flags de conformidade. Opera de forma idempotente: pode ser
    chamada múltiplas vezes sem duplicar entradas.

    Args:
        agente: Instância de AgentTemplate a ser atualizada.
    """
    # Injeta tools obrigatórias (sem duplicar)
    tools_atuais = list(agente.tool_allowlist or [])
    for tool in KIT_TOOLS:
        if tool not in tools_atuais:
            tools_atuais.append(tool)
    agente.tool_allowlist = tools_atuais

    # Injeta flags no spec_json (preserva campos existentes)
    spec = dict(agente.spec_json or {})
    spec.update(KIT_SPEC_FLAGS)
    agente.spec_json = spec

    agente.save(update_fields=["tool_allowlist", "spec_json"])
