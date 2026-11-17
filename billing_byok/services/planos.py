# TRACE: 008-alta-coesao-baixo-acoplamento | Catálogo padrão de planos de cobrança (T180). | sha256:18a3214c
"""Catálogo padrão de planos de cobrança (T180).

Um ambiente novo precisa de um catálogo mínimo: as telas de billing, o
provisionamento de tenant e os limites de uso leem ``BillingPlan``, e sem
nenhum plano um tenant recém-criado fica sem configuração válida.

Os planos aqui são **referência de produto** (limites e flags), não preço
comercial — o valor comercial é ajustado por operação; o código garante o
catálogo e a consistência dos campos.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from billing_byok.models import BillingPlan

NOME_PLANO_PADRAO = "Plano Pro"
NOME_PLANO_GRATUITO = "open-source"


@dataclass(frozen=True)
class DefinicaoPlano:
    """Limites e permissões de um plano do catálogo padrão."""

    name: str
    price_monthly: float
    max_departments: int
    max_agents_per_dept: int
    max_monthly_tokens: int
    allow_custom_llm_provider: bool = False
    allow_external_mcp: bool = False
    campos: dict = field(default_factory=dict, repr=False, compare=False)

    def defaults(self) -> dict:
        """Payload de criação para ``BillingPlan.objects.get_or_create``."""
        return {
            "price_monthly": self.price_monthly,
            "max_departments": self.max_departments,
            "max_agents_per_dept": self.max_agents_per_dept,
            "max_monthly_tokens": self.max_monthly_tokens,
            "allow_custom_llm_provider": self.allow_custom_llm_provider,
            "allow_external_mcp": self.allow_external_mcp,
        }


# Catálogo mínimo: open-source (gratuito, ilimitado, para uso livre da empresa),
# entrada (Starter), padrão (Pro) e topo (Enterprise).
CATALOGO_PADRAO: tuple[DefinicaoPlano, ...] = (
    DefinicaoPlano(
        name=NOME_PLANO_GRATUITO,
        price_monthly=0.00,
        max_departments=99,
        max_agents_per_dept=999,
        max_monthly_tokens=999_999_999_999,
        allow_custom_llm_provider=True,
        allow_external_mcp=True,
    ),
    DefinicaoPlano(
        name="Plano Starter",
        price_monthly=49.00,
        max_departments=1,
        max_agents_per_dept=3,
        max_monthly_tokens=500_000,
    ),
    DefinicaoPlano(
        name="Plano Pro",
        price_monthly=199.00,
        max_departments=5,
        max_agents_per_dept=10,
        max_monthly_tokens=2_000_000,
        allow_custom_llm_provider=True,
        allow_external_mcp=True,
    ),
    DefinicaoPlano(
        name="Plano Enterprise",
        price_monthly=799.00,
        max_departments=50,
        max_agents_per_dept=100,
        max_monthly_tokens=20_000_000,
        allow_custom_llm_provider=True,
        allow_external_mcp=True,
    ),
)


def garantir_planos_padrao() -> dict[str, BillingPlan]:
    """Cria (ou recupera) o catálogo padrão. Idempotente.

    Não sobrescreve planos já existentes: ajustar preço/limites em operação é
    legítimo e esta função não pode apagar a decisão comercial.

    Returns:
        Mapeamento nome do plano → instância persistida.
    """
    planos: dict[str, BillingPlan] = {}
    for definicao in CATALOGO_PADRAO:
        plano, _ = BillingPlan.objects.get_or_create(
            name=definicao.name, defaults=definicao.defaults()
        )
        planos[definicao.name] = plano
    return planos


def plano_padrao() -> BillingPlan:
    """Plano atribuído a tenants novos quando nenhum é informado."""
    return garantir_planos_padrao()[NOME_PLANO_PADRAO]


def plano_gratuito() -> BillingPlan:
    """Plano gratuito sempre, atribuído a cadastros públicos sem cobrança."""
    return garantir_planos_padrao()[NOME_PLANO_GRATUITO]
