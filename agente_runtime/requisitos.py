# TRACE: 008-alta-coesao-baixo-acoplamento | RequirementAgent — validação de regras declarativas para agentes. | sha256:692e6632
"""RequirementAgent — validação de regras declarativas para agentes.

Fornece validação de requisitos de comportamento (ex: "fale em português")
integrada ao nó _gate() do react_loop.

Uso no react_loop:
    regras = extrair_requisitos(agent_template.gates_config)
    if regras:
        resultado = validar_requisitos(mensagens, regras)
        if not resultado["aprovado"]:
            return StepOutcome(error="Requirement violado")
"""

import logging
import re

logger = logging.getLogger(__name__)

# Templates padrão de requisitos (PT-BR)
TEMPLATES_PADRAO = [
    {
        "nome": "Comunicação Profissional",
        "condicoes": [
            "fale em português",
            "tom profissional",
            "não invente dados",
        ],
        "acao_se_violar": "avisar_e_parar",
    },
    {
        "nome": "Confirmar Ações",
        "condicoes": [
            "confirme antes de ações destrutivas",
            "liste opções antes de decidir",
        ],
        "acao_se_violar": "pedir_confirmacao",
    },
    {
        "nome": "Respostas Objetivas",
        "condicoes": [
            "seja direto e objetivo",
            "evite rodeios",
            "use listas quando apropriado",
        ],
        "acao_se_violar": "reformular",
    },
    {
        "nome": "Segurança e Privacidade",
        "condicoes": [
            "não compartilhe dados sensíveis",
            "não execute código arbitrário",
            "confirme antes de ações irreversíveis",
        ],
        "acao_se_violar": "bloquear",
    },
]


def obter_templates() -> list[dict]:
    """Retorna os templates padrão de requisitos.

    Returns:
        Lista de dicts com nome, condicoes e acao_se_violar
    """
    return TEMPLATES_PADRAO.copy()


def extrair_requisitos(gates_config: dict) -> list[str]:
    """Extrai regras de gates_config.

    Procura por chave 'requirement' em gates_config e retorna
    a lista de condições.

    Args:
        gates_config: Configuração de gates do AgentTemplate

    Returns:
        Lista de strings com as regras (vazia se não houver requirement)
    """
    if not gates_config:
        return []
    if not isinstance(gates_config, dict):
        return []

    requirement = gates_config.get("requirement")
    if not requirement:
        return []

    texto = requirement.get("texto", "")
    if not texto:
        return []

    # Separar por vírgula ou ponto e vírgula
    regras = [r.strip() for r in re.split(r"[;,]", texto) if r.strip()]
    return regras


def validar_requisitos(mensagens: list[dict], regras: list[str]) -> dict:
    """Valida se as mensagens cumprem as regras de comportamento.

    Args:
        mensagens: Lista de dicts {'role': ..., 'content': ...}
        regras: Lista de strings com as regras

    Returns:
        Dict com 'aprovado' (bool) e 'violacoes' (lista)
    """
    if not regras:
        return {"aprovado": True, "violacoes": []}

    violacoes = []
    conteudo_total = " ".join(
        m.get("content", "") for m in mensagens if m.get("role") == "assistant"
    ).lower()

    for regra in regras:
        regra_lower = regra.lower()

        # Validações básicas baseadas em palavras-chave
        if "português" in regra_lower or "portugues" in regra_lower:
            # Verificar se há palavras em inglês óbvias
            palavras_ingles = ["hello", "how can i help", "thank you", "please"]
            for palavra in palavras_ingles:
                if palavra in conteudo_total:
                    violacoes.append(f"Regra '{regra}': conteúdo contém texto em inglês")
                    break

        if "não invente" in regra_lower or "nao invente" in regra_lower:
            # Verificar marcadores de incerteza excessiva
            marcadores = [
                "imagino que",
                "acho que",
                "talvez",
                "não tenho certeza mas",
            ]
            for marcador in marcadores:
                if marcador in conteudo_total:
                    violacoes.append(f"Regra '{regra}': possível invenção detectada")
                    break

    return {
        "aprovado": len(violacoes) == 0,
        "violacoes": violacoes,
    }


def registrar_viacao(sessao, violacao: str) -> None:
    """Registra violação de requirement em AgentSession e SecurityEvent.

    Args:
        sessao: Instância de AgentSession
        violacao: Descrição da violação
    """
    # Incrementar contador
    sessao.requirement_violations = getattr(sessao, "requirement_violations", 0) + 1
    sessao.save(update_fields=["requirement_violations"])

    # Log de segurança
    try:
        from agente_runtime.models import AgentTraceEvent

        AgentTraceEvent.objects.create(
            session=sessao,
            turn=sessao.current_turn,
            tipo="gate",
            no="requirement_violation",
            detalhe={"violacao": violacao},
        )
    except Exception:
        logger.debug("Erro ao registrar trace de violação", exc_info=True)
