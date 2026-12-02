# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução da configuração efetiva de memória agêntica. | sha256:e3752daa
"""Resolução da configuração efetiva de memória agêntica.

Aplica precedência por escopo (usuário > agente > departamento > tenant) e
fornece defaults seguros quando não há configuração explícita.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ConfiguracaoEfetiva:
    """Configuração efetiva de memória para um contexto de execução."""

    working_habilitado: bool = True
    episodic_habilitado: bool = True
    semantic_habilitado: bool = True
    procedural_habilitado: bool = True
    min_confianca: float = 0.3
    max_itens_injecao: int = 10
    max_tokens_injecao: int = 1200
    max_notas_por_escopo: int = 1000
    max_episodios_por_sessao: int = 100
    retencao_episodios_dias: int = 90
    retencao_notas_dias: int = 365
    anonimizar_dados_sensiveis: bool = True
    dreaming_habilitado: bool = True
    dreaming_revisao_humana: bool = True
    legado_leitura_habilitado: bool = True
    escopo_origem: str = "default"


def _de_modelo(config: Any, escopo_origem: str) -> ConfiguracaoEfetiva:
    """Converte ``ConfiguracaoMemoria`` em configuração efetiva imutável."""
    return ConfiguracaoEfetiva(
        working_habilitado=bool(config.working_habilitado),
        episodic_habilitado=bool(config.episodic_habilitado),
        semantic_habilitado=bool(config.semantic_habilitado),
        procedural_habilitado=bool(config.procedural_habilitado),
        min_confianca=float(getattr(config, "min_confianca_injecao", 0.3)),
        max_itens_injecao=int(getattr(config, "max_itens_injecao", 10)),
        max_tokens_injecao=int(getattr(config, "max_tokens_injecao", 1200)),
        max_notas_por_escopo=int(config.max_notas_por_escopo),
        max_episodios_por_sessao=int(config.max_episodios_por_sessao),
        retencao_episodios_dias=int(config.retencao_episodios_dias),
        retencao_notas_dias=int(config.retencao_notas_dias),
        anonimizar_dados_sensiveis=bool(config.anonimizar_dados_sensiveis),
        dreaming_habilitado=bool(config.dreaming_habilitado),
        dreaming_revisao_humana=bool(config.dreaming_revisao_humana),
        legado_leitura_habilitado=bool(getattr(config, "legado_leitura_habilitado", True)),
        escopo_origem=escopo_origem,
    )


def resolver_configuracao_efetiva(contexto: dict) -> ConfiguracaoEfetiva:
    """Resolve a configuração efetiva por precedência de escopo.

    Precedência: usuário > agente > departamento > tenant. A primeira
    configuração encontrada vence; ausência total usa defaults seguros.
    """
    try:
        from memoria_agentica.models import ConfiguracaoMemoria
    except Exception:
        return ConfiguracaoEfetiva()

    consultas = [
        ("usuario", {"usuario_id": contexto.get("usuario_id")}),
        ("agente", {"agente_id": contexto.get("agente_id")}),
        ("department", {"department_id": contexto.get("department_id")}),
        ("tenant", {"tenant_id": contexto.get("tenant_id")}),
    ]
    for escopo_origem, filtro in consultas:
        valor = next(iter(filtro.values()))
        if not valor:
            continue
        try:
            config = ConfiguracaoMemoria.objects.filter(**filtro).first()
        except Exception:
            # ID inválido/não compatível com o campo: ignora escopo e segue precedência.
            continue
        if config is not None:
            return _de_modelo(config, escopo_origem)
    return ConfiguracaoEfetiva()
