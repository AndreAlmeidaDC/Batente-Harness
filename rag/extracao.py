# TRACE: 008-alta-coesao-baixo-acoplamento | Extração de entidades e relações por chunk via LLM com schema estrito. | sha256:65488d6c
"""Extração de entidades e relações por chunk via LLM com schema estrito."""

import json
import logging

from rag.llm import chamar_llm_json
from rag.schema import obter_schema

logger = logging.getLogger(__name__)

PROMPT_EXTRAICAO = (
    "Você é um extrator de conhecimento. Extraia entidades e relações do "
    "trecho fornecido usando APENAS os tipos listados no schema. Entidades "
    "são instâncias nomeadas (nomes de pessoas, empresas, conceitos, "
    "documentos, datas, locais). Relações conectam duas entidades com um "
    "tipo de relação válido. Retorne JSON com duas chaves: 'entidades' "
    "(lista de objetos com 'nome', 'tipo', 'descricao') e 'relacoes' "
    "(lista de objetos com 'origem', 'destino', 'tipo', 'descricao' e "
    "'confianca', numero de 0 a 1 entre origem e destino)."
)


def extrair_entidades_do_chunk(*, tenant_id, texto: str, schema: dict | None = None) -> dict:
    """Extrai entidades e relações de um único chunk.

    Args:
        tenant_id: UUID do tenant.
        texto: conteúdo do chunk.
        schema: schema ontológico; se ausente, usa o arquivo versionado.

    Returns:
        Dict com ``entidades`` e ``relacoes``.
    """
    if schema is None:
        schema = obter_schema()

    tipos_entidade = (
        ", ".join(sorted((schema.get("tipos_entidade") or {}).keys())) or "DESCONHECIDO"
    )
    tipos_relacao = (
        ", ".join(sorted((schema.get("tipos_relacionamento") or {}).keys())) or "RELACIONADO_A"
    )

    prompt = (
        f"Schema de tipos de entidade: {tipos_entidade}\n"
        f"Schema de tipos de relação: {tipos_relacao}\n\n"
        f"Trecho:\n{texto[:3000]}"
    )

    try:
        resultado = chamar_llm_json(tenant_id, PROMPT_EXTRAICAO, prompt)
    except Exception as exc:  # noqa: BLE001 - extração não bloqueia o pipeline
        logger.warning("Falha na extração de entidades: %s", exc)
        return {"entidades": [], "relacoes": []}

    return {
        "entidades": resultado.get("entidades", []),
        "relacoes": resultado.get("relacoes", []),
    }
