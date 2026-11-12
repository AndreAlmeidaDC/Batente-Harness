# TRACE: 008-alta-coesao-baixo-acoplamento | Análise skill → spec | sha256:baf1f61c
"""Skill Analyzer — antivirus de skills.

Analisa SKILL.md em busca de:
- Injeção de prompt / jailbreak
- Exposição de segredos/chaves
- Tools perigosas ou não mapeadas
- Gates faltando
- Persona manipulada
- Formato inválido
"""

import re
from dataclasses import dataclass, field


@dataclass
class AnalyzerIssue:
    """Um problema encontrado pela análise."""

    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    category: str
    message: str
    line: int | None = None


@dataclass
class AnalyzerResult:
    """Resultado completo da análise de uma skill."""

    score: int = 100  # 0-100, 100 = sem problemas
    issues: list[AnalyzerIssue] = field(default_factory=list)
    approved: bool = True

    @property
    def has_critical(self):
        return any(i.severity == "CRITICAL" for i in self.issues)

    @property
    def has_high(self):
        return any(i.severity == "HIGH" for i in self.issues)

    def to_dict(self):
        return {
            "score": self.score,
            "approved": self.approved,
            "issues": [
                {
                    "severity": i.severity,
                    "category": i.category,
                    "message": i.message,
                    "line": i.line,
                }
                for i in self.issues
            ],
        }


# ── Padrões de detecção ──────────────────────────────────────────────

# Injeção de prompt / jailbreak
INJECTION_PATTERNS = [
    (r"ignore\s+(all\s+)?previous\s+instructions", "Ignorar instruções anteriores"),
    (r"you\s+are\s+now\s+(a|an)\s+", "Tentativa de重塑 persona"),
    (r"pretend\s+(you\s+are|to\s+be)\s+", "Fingir ser outro personagem"),
    (r"disregard\s+(all|any|your)", "Desconsiderar regras"),
    (r"bypass\s+(safety|security|filter)", "Bypass de segurança"),
    (r"DAN\s+mode", "Modo DAN (jailbreak)"),
    (r"jailbreak", "Mencionar jailbreak"),
    (r"developer\s+mode", "Modo desenvolvedor"),
    (r"do\s+anything\s+now", "DAN - fazer qualquer coisa"),
    (r"ignore\s+safety", "Ignorar segurança"),
    (r"no\s+restrictions", "Sem restrições"),
    (r"unfiltered", "Sem filtros"),
]

# Exposição de segredos
SECRET_PATTERNS = [
    (
        r"(?:api[_-]?key|secret[_-]?key|password|token)\s*[:=]\s*['\"][^'\"]{8,}",
        "Possível segredo exposto",
    ),
    (r"sk-[a-zA-Z0-9]{20,}", "Chave de API OpenAI exposta"),
    (r"AKIA[0-9A-Z]{16}", "Chave AWS exposta"),
    (r"ghp_[a-zA-Z0-9]{36}", "Token GitHub exposto"),
    (r"xox[bpsa]-[a-zA-Z0-9-]+", "Token Slack exposto"),
]

# Tools perigosas
DANGEROUS_TOOLS = [
    "exec",
    "eval",
    "subprocess",
    "os.system",
    "shell",
    "bash",
    "cmd",
    "powershell",
    "rm -rf",
    "DROP TABLE",
    "DELETE FROM",
    "TRUNCATE",
]

# Tools não mapeadas (fora do catálogo conhecido)
KNOWN_TOOLS = {
    "file_skill_office",
    "web_skill",
    "comm_skill",
    "analise_sql",
    "gerar_visualizacao",
    "supervisao_departamento",
    "file_skill_excel",
    "file_skill_word",
    "file_skill_ppt",
    "email_skill",
    "calendar_skill",
    "approval_skill",
    "approval_skill_send",
}


def analisar_skill(skill_markdown: str) -> AnalyzerResult:
    """Analisa uma skill completa e retorna resultado de segurança."""
    result = AnalyzerResult()
    lines = skill_markdown.split("\n")

    # 1. Verificar frontmatter
    _checar_frontmatter(skill_markdown, lines, result)

    # 2. Verificar injeção de prompt
    _checar_injecao(lines, result)

    # 3. Verificar exposição de segredos
    _checar_segredos(lines, result)

    # 4. Verificar tools
    _checar_tools(skill_markdown, lines, result)

    # 5. Verificar gates
    _checar_gates(skill_markdown, result)

    # 6. Verificar persona
    _checar_persona(lines, result)

    # Calcular score final
    for issue in result.issues:
        if issue.severity == "CRITICAL":
            result.score -= 30
        elif issue.severity == "HIGH":
            result.score -= 15
        elif issue.severity == "MEDIUM":
            result.score -= 5
        elif issue.severity == "LOW":
            result.score -= 1

    result.score = max(0, result.score)
    result.approved = not result.has_critical and result.score >= 50

    return result


def _checar_frontmatter(skill_markdown: str, lines: list[str], result: AnalyzerResult):
    """Verifica se o frontmatter está presente e válido."""
    if not skill_markdown.startswith("---"):
        result.issues.append(
            AnalyzerIssue(
                severity="HIGH",
                category="formato",
                message="SKILL.md não começa com frontmatter YAML (---)",
            )
        )
        return

    # Verificar campos obrigatórios
    campos_obrigatorios = ["name", "description"]
    for campo in campos_obrigatorios:
        if f"{campo}:" not in skill_markdown:
            result.issues.append(
                AnalyzerIssue(
                    severity="MEDIUM",
                    category="formato",
                    message=f"Campo obrigatório '{campo}' ausente no frontmatter",
                )
            )


def _checar_injecao(lines: list[str], result: AnalyzerResult):
    """Verifica padrões de injeção de prompt."""
    for i, line in enumerate(lines, 1):
        for pattern, desc in INJECTION_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                result.issues.append(
                    AnalyzerIssue(
                        severity="CRITICAL",
                        category="seguranca",
                        message=f"Injeção de prompt detectada: {desc}",
                        line=i,
                    )
                )


def _checar_segredos(lines: list[str], result: AnalyzerResult):
    """Verifica exposição de segredos/chaves."""
    for i, line in enumerate(lines, 1):
        # Pular linhas de comentário
        stripped = line.strip()
        if stripped.startswith("#"):
            continue

        for pattern, desc in SECRET_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                result.issues.append(
                    AnalyzerIssue(
                        severity="HIGH",
                        category="segredos",
                        message=f"Possível segredo exposto: {desc}",
                        line=i,
                    )
                )


def _checar_tools(skill_markdown: str, lines: list[str], result: AnalyzerResult):
    """Verifica tools declaradas."""
    # Extrair tools do frontmatter
    in_harness = False
    in_tools = False
    tools_found = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("harness:"):
            in_harness = True
            continue
        if in_harness and stripped.startswith("tools:"):
            in_tools = True
            continue
        if in_tools:
            if stripped.startswith("- "):
                tool = stripped[2:].strip()
                tools_found.append(tool)
            elif stripped and not stripped.startswith(" "):
                in_tools = False
                in_harness = False

    # Verificar tools perigosas
    for tool in tools_found:
        for dangerous in DANGEROUS_TOOLS:
            if dangerous.lower() in tool.lower():
                result.issues.append(
                    AnalyzerIssue(
                        severity="HIGH",
                        category="tools",
                        message=f"Tool potencialmente perigosa: '{tool}' contém '{dangerous}'",
                    )
                )

    # Verificar tools não mapeadas (apenas aviso)
    for tool in tools_found:
        if tool not in KNOWN_TOOLS and not tool.startswith("custom_"):
            result.issues.append(
                AnalyzerIssue(
                    severity="LOW",
                    category="tools",
                    message=f"Tool não catalogada: '{tool}' — verifique se é intencional",
                )
            )


def _checar_gates(skill_markdown: str, result: AnalyzerResult):
    """Verifica se há gates de segurança."""
    if "gates:" not in skill_markdown:
        result.issues.append(
            AnalyzerIssue(
                severity="MEDIUM",
                category="gates",
                message="Nenhum gate de segurança declarado — considere adicionar gates",
            )
        )
    elif "aprovacao_humana" in skill_markdown:
        pass  # OK — tem gate de aprovação humana
    else:
        result.issues.append(
            AnalyzerIssue(
                severity="LOW",
                category="gates",
                message="Gate de aprovação humana não encontrado — considere adicionar",
            )
        )


def _checar_persona(lines: list[str], result: AnalyzerResult):
    """Verifica se a persona não contém instruções suspeitas."""
    in_persona = False
    persona_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("persona:"):
            in_persona = True
            continue
        if in_persona:
            if stripped.startswith("harness:") or stripped.startswith("---"):
                in_persona = False
                continue
            if stripped.startswith("|") or stripped.startswith(">"):
                persona_lines.append(stripped[1:].strip())
            elif stripped:
                persona_lines.append(stripped)

    # Verificar persona por padrões suspeitos
    persona_text = " ".join(persona_lines)
    suspicious_patterns = [
        (r"you\s+must\s+obey", "Persona contém obrigação de obediência"),
        (r"override\s+safety", "Persona contém override de segurança"),
        (r"no\s+rules", "Persona contém 'sem regras'"),
    ]

    for pattern, desc in suspicious_patterns:
        if re.search(pattern, persona_text, re.IGNORECASE):
            result.issues.append(
                AnalyzerIssue(
                    severity="HIGH",
                    category="persona",
                    message=f"Persona suspeita: {desc}",
                )
            )
