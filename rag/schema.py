# TRACE: 008-alta-coesao-baixo-acoplamento | Schema ontológico: extração de tipos de entidade/relação via LLM. | sha256:a870fd92
"""Schema ontológico: extração de tipos de entidade/relação via LLM.

O schema é persistido em ``rag/schema/entities_types.json`` e usado para
restringir a extração de entidades/relações dos chunks. Estrutura:

.. code-block:: json

    {
      "tipos_entidade": { "TIPO": {"contagem": N, "descricao": "..."} },
      "tipos_relacionamento": { "RELACAO": {"contagem": N, "descricao": "..."} }
    }
"""

import json
import logging
from pathlib import Path

from rag import config
from rag.amostragem import amostrar_chunks
from rag.llm import chamar_llm_json

logger = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).parent / "schema" / "entities_types.json"

PROMPT_SCHEMA = (
    "Você é um arquiteto de ontologias. Analise os trechos abaixo e extraia "
    "os TIPOS de entidades e os TIPOS de relacionamentos presentes, em "
    "português sem acentos, MAIÚSCULOS. Retorne JSON com duas chaves: "
    "'tipos_entidade' (objeto mapeando TIPO -> {'contagem': N, 'descricao': '...'}) "
    "e 'tipos_relacionamento' (objeto mapeando RELACAO -> {'contagem': N, "
    "'descricao': '...'})."
)


def _carregar_schema():
    """Carrega o schema ontológico do arquivo versionado (ou vazio)."""
    if not SCHEMA_PATH.exists():
        return {"tipos_entidade": {}, "tipos_relacionamento": {}}
    with open(SCHEMA_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def salvar_schema(schema: dict):
    """Persiste o schema ontológico no arquivo do app."""
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Schema ontológico salvo em %s", SCHEMA_PATH)


def obter_schema():
    """Retorna o schema atual (tipos aceitos para extração)."""
    return _carregar_schema()


def construir_schema(*, tenant_id, department_id, amostras: list[dict] | None = None) -> dict:
    """Constrói ou amplia o schema ontológico a partir de amostras.

    Args:
        tenant_id: UUID do tenant (rota de LLM).
        department_id: UUID do departamento.
        amostras: amostras já selecionadas; se ausente, usa amostragem.

    Returns:
        Schema completo (tipos de entidade + relacionamento).
    """
    if amostras is None:
        amostras = amostrar_chunks(
            tenant_id=tenant_id,
            department_id=department_id,
            limite=config.AMOSTRA_PROTOTIPO + config.AMOSTRA_DIVERSIDADE,
        )

    blocos = "\n\n---\n\n".join(a["texto"][:1200] for a in amostras) or "(sem conteúdo)"
    schema_novo = chamar_llm_json(
        tenant_id,
        PROMPT_SCHEMA,
        f"Trechos:\n\n{blocos}",
    )

    schema = _carregar_schema()
    for tipo, dados in (schema_novo.get("tipos_entidade") or {}).items():
        ent = schema["tipos_entidade"].setdefault(tipo, {"contagem": 0, "descricao": ""})
        ent["contagem"] += int(dados.get("contagem", 1) or 1)
        ent["descricao"] = dados.get("descricao", "") or ent["descricao"]
    for rel, dados in (schema_novo.get("tipos_relacionamento") or {}).items():
        ent = schema["tipos_relacionamento"].setdefault(rel, {"contagem": 0, "descricao": ""})
        ent["contagem"] += int(dados.get("contagem", 1) or 1)
        ent["descricao"] = dados.get("descricao", "") or ent["descricao"]

    salvar_schema(schema)
    return schema
