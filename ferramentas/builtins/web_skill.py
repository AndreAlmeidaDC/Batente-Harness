# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: web_skill - HTTP com allowlist | sha256:24f8197e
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
    from permissoes.filtro_saida import FiltroDeSaida, SaidaBloqueada

    try:
        FiltroDeSaida().validar(url, session_id=str(ctx.get("session_id", "")))
    except SaidaBloqueada as exc:
        return {"erro": str(exc)}
    import httpx

    try:
        resp = httpx.get(url, timeout=15, follow_redirects=True)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        return {"erro": f"Falha ao consultar {url}: {exc}"}
    texto = resp.text[:_PREVIEW_LIMITE]
    return {"url": url, "status": resp.status_code, "preview": texto}