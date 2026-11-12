# TRACE: 008-alta-coesao-baixo-acoplamento | Especificação declarativa do agente (AgentSpec). | sha256:4da92d0e
"""Especificação declarativa do agente (AgentSpec).

Define o contrato entre o designer no-code e o runtime: persona (skill),
kit (blueprint), ferramentas permitidas, gates, verificadores, limites,
schema de saída e modelo LLM. O princípio é "prompt sugere, código impõe":
a estrutura, a segurança e os limites vivem aqui, nunca apenas no prompt.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

BLUEPRINTS = frozenset(
    {"react_loop", "react_reflexivo", "vision_loop", "spec_loop", "geracao_loop", "analista_dados"}
)

GATES_TIPOS = frozenset({"aprovacao", "clarificacao", "checklist"})

VERIFICADORES_CONHECIDOS = frozenset(
    {"planilha_office", "lint_python", "presenca_arquivo", "schema"}
)


class LimiteEspec(BaseModel):
    """Limites de execução da sessão."""

    max_turns: int = Field(default=15, ge=1, le=200, description="Máximo de turnos")
    budget_limit: float = Field(default=10.0, ge=0, description="Orçamento da sessão em USD")
    max_correcoes: int = Field(
        default=3, ge=0, description="Máximo de ciclos de correção por verificação"
    )
    timeout_llm_s: int = Field(
        default=60, ge=1, description="Timeout da chamada de LLM em segundos"
    )
    # ── ReAct + Reflexão ─────────────────────────────────────────────
    modo_reflexivo: bool = Field(
        default=False,
        description="Ativa auto-avaliação da resposta final antes de encerrar",
    )
    max_ciclos_reflexao: int = Field(
        default=2,
        ge=0,
        le=10,
        description="Máximo de ciclos de auto-correção por sessão",
    )

    def dentro_do_limite(self, valor: float) -> bool:
        """True se o custo informado está dentro do orçamento da sessão."""
        return valor <= self.budget_limit


class GateEspec(BaseModel):
    """Gate determinístico (aprovação, clarificação ou checklist)."""

    nome: str = Field(min_length=1)
    tipo: str = Field(pattern="|".join(GATES_TIPOS))
    condicao: str = ""
    exigido: bool = True

    @field_validator("tipo")
    @classmethod
    def _validar_tipo(cls, valor: str) -> str:
        if valor not in GATES_TIPOS:
            raise ValueError(f"Tipo de gate desconhecido: {valor}")
        return valor

    def regra_deve_aplicar(self, contexto: dict) -> bool:
        """Indica se o gate deve ser aplicado ao contexto da ação.

        A condição declarada é linguagem natural para auditoria humana; em
        código, um gate de aprovação exigido vale para toda ação mutável.
        """
        return self.exigido


class VerificadorEspec(BaseModel):
    """Referência a um verificador de artefato do app `verificacao`."""

    tipo: str = Field(min_length=1)
    artefato_ref: str = ""

    @field_validator("tipo")
    @classmethod
    def _validar_tipo(cls, valor: str) -> str:
        if valor not in VERIFICADORES_CONHECIDOS:
            raise ValueError(f"Verificador desconhecido: {valor}")
        return valor


class ToolSpec(BaseModel):
    """Ferramenta permitida para o agente (allowlist imposta em código)."""

    nome: str = Field(min_length=1)


class ModeloEspec(BaseModel):
    """Modelo LLM do agente (resolvido via ServicoDeModelos)."""

    provider: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    api_base_url: str = ""


class AgentSpec(BaseModel):
    """Especificação completa de um agente.

    Serializada no `AgentTemplate.spec_json` e gerada pelo designer no-code
    ou pelo parser de SKILL.md.
    """

    nome: str = Field(min_length=1, max_length=200)
    descricao: str = ""
    versao: str = "1.0"
    persona: str = ""
    skill_markdown: str = ""
    blueprint: str = Field(default="react_loop")
    tools: list[ToolSpec] = Field(default_factory=list)
    gates: list[GateEspec] = Field(default_factory=list)
    verificadores: list[VerificadorEspec] = Field(default_factory=list)
    limites: LimiteEspec = Field(default_factory=LimiteEspec)
    output_schema: dict | None = None
    modelo: ModeloEspec | None = None

    @field_validator("blueprint")
    @classmethod
    def _validar_blueprint(cls, valor: str) -> str:
        if valor not in BLUEPRINTS:
            raise ValueError(f"Blueprint desconhecido: {valor}")
        return valor

    def ferramentas_permitidas(self) -> set[str]:
        """Retorna o conjunto de nomes de ferramentas permitidas."""
        return {t.nome for t in self.tools}

    def exige_aprovacao(self) -> bool:
        """True se a spec declara ao menos um gate de aprovação."""
        return any(g.tipo == "aprovacao" for g in self.gates)

    def resumo(self) -> dict:
        """Visão compacta da spec para logs e auditoria."""
        return {
            "nome": self.nome,
            "versao": self.versao,
            "blueprint": self.blueprint,
            "tools": sorted(self.ferramentas_permitidas()),
            "gates": [g.nome for g in self.gates],
            "verificadores": [v.tipo for v in self.verificadores],
            "modelo": self.modelo.model_name if self.modelo else None,
            "reflexao": {
                "modo_reflexivo": self.limites.modo_reflexivo,
                "max_ciclos": self.limites.max_ciclos_reflexao,
            },
        }
