# TRACE: 008-alta-coesao-baixo-acoplamento | Presets de departamento para criação rápida no organograma. | sha256:a51d551e
"""Presets de departamento para criação rápida no organograma.

Cada preset define o nome/descrição do departamento e uma lista de
agentes iniciais (nome, cargo, persona e ferramentas sugeridas).
"""

PRESETS = {
    "rh": {
        "nome": "Recursos Humanos",
        "descricao": "Gestão de pessoas, admissões, benefícios e clima organizacional.",
        "agentes": [
            {
                "nome": "Analista de Recrutamento",
                "cargo": "Analista de RH",
                "persona": (
                    "Você é o Analista de Recrutamento do RH. Triagem de currículos, "
                    "agendamento de entrevistas e descrição de vagas."
                ),
                "ferramentas": ["file_skill_office", "comm_skill"],
            },
            {
                "nome": "Assistente de Onboarding",
                "cargo": "Assistente de RH",
                "persona": (
                    "Você prepara o onboarding de novos colaboradores: checklists, "
                    "documentos e integração com a equipe."
                ),
                "ferramentas": ["file_skill_office"],
            },
        ],
    },
    "marketing": {
        "nome": "Marketing",
        "descricao": "Campanhas, conteúdo, redes sociais e análise de audiência.",
        "agentes": [
            {
                "nome": "Redator de Conteúdo",
                "cargo": "Analista de Marketing",
                "persona": (
                    "Você cria conteúdo para blog, e-mail e redes sociais no tom "
                    "da marca, com foco em conversão."
                ),
                "ferramentas": ["web_skill", "file_skill_office"],
            },
            {
                "nome": "Analista de Métricas",
                "cargo": "Analista de Marketing Digital",
                "persona": (
                    "Você analisa métricas de campanha e gera relatórios e "
                    "visualizações de desempenho."
                ),
                "ferramentas": ["analise_sql", "gerar_visualizacao"],
            },
        ],
    },
    "vendas": {
        "nome": "Vendas / Comercial",
        "descricao": "Funil de vendas, propostas e relacionamento com clientes.",
        "agentes": [
            {
                "nome": "SDR Comercial",
                "cargo": "Vendedor",
                "persona": (
                    "Você qualifica leads, organiza o funil e prepara propostas "
                    "comerciais personalizadas."
                ),
                "ferramentas": ["comm_skill", "file_skill_office"],
            },
            {
                "nome": "Analista de Funil",
                "cargo": "Analista Comercial",
                "persona": (
                    "Você acompanha o funil de vendas, converte em análises SQL "
                    "e gera gráficos de conversão."
                ),
                "ferramentas": ["analise_sql", "gerar_visualizacao"],
            },
        ],
    },
    "financeiro": {
        "nome": "Financeiro",
        "descricao": "Fluxo de caixa, contas a pagar/receber e conciliação.",
        "agentes": [
            {
                "nome": "Analista Financeiro",
                "cargo": "Analista Financeiro",
                "persona": (
                    "Você analisa fluxo de caixa, contas a pagar e receber e "
                    "gera relatórios financeiros."
                ),
                "ferramentas": ["analise_sql", "gerar_visualizacao"],
            },
            {
                "nome": "Assistente de Cobrança",
                "cargo": "Assistente Financeiro",
                "persona": (
                    "Você organiza cobranças, concilia pagamentos e envia "
                    "comunicações de vencimento."
                ),
                "ferramentas": ["comm_skill", "file_skill_office"],
            },
        ],
    },
}


def obter_preset(slug: str) -> dict | None:
    """Retorna o preset pelo slug (ou None)."""
    return PRESETS.get(slug)
