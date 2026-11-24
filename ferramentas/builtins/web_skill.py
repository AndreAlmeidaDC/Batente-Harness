# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: web_skill - HTTP com allowlist | sha256:129ffb8b
"""Tool built-in: web_skill - Consulta HTTP respeitando allowlist de egress."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool

_PREVIEW_LIMITE = 3000


class WebSkillSchema(BaseModel):
    url: str = Field(description="URL pública a consultar (domínio na allowlist de egress)")


@registrar_tool(
    nome="web_skill",
    descricao="Consulta páginas e APIs externas respeitando a allowlist de domínios do tenant.",
    esquema=WebSkillSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def web_skill(url: str, ctx: dict | None = None):
    from permissoes.filtro_saida import SaidaBloqueada, requisicao_egress

    session_id = (ctx or {}).get("session_id") or None
    import httpx

    try:
        resp = requisicao_egress(
            "GET",
            url,
            exigir_dominio=True,
            session_id=str(session_id) if session_id else None,
            timeout=15,
        )
        resp.raise_for_status()
    except SaidaBloqueada as exc:
        return {"erro": str(exc)}
    except httpx.HTTPError as exc:
        return {"erro": f"Falha ao consultar {url}: {exc}"}
    texto = resp.text[:_PREVIEW_LIMITE]
    return {"url": url, "status": resp.status_code, "preview": texto}
