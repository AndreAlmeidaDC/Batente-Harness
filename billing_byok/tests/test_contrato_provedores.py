# TRACE: 008-alta-coesao-baixo-acoplamento | Item 9: teste de contrato opcional com os provedores de verdade. | sha256:28e6a9bf
"""Item 9: teste de contrato opcional com os provedores de verdade.

Sem a chave no ambiente (caso do CI) o teste é pulado. Com ``GROQ_API_KEY``/
``GOOGLE_API_KEY`` ele confere que a base OpenAI-compatível usada no chat
responde — é o teste que teria pego o erro de URL do item 9 (o
``ChatOpenAI`` monta ``<base>/chat/completions``).
"""

import os

import pytest

GROQ_BASE = "https://api.groq.com/openai/v1"
GOOGLE_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"


@pytest.mark.parametrize(
    "base_url,chave_env",
    [(GROQ_BASE, "GROQ_API_KEY"), (GOOGLE_BASE, "GOOGLE_API_KEY")],
    ids=["groq", "google"],
)
def test_contrato_base_openai_compativel(base_url, chave_env):
    """GET /models na base OpenAI-compatível responde 200 com a chave real."""
    chave = os.getenv(chave_env)
    if not chave:
        pytest.skip(f"{chave_env} ausente — contrato só roda com chave real")

    import httpx

    resposta = httpx.get(
        f"{base_url}/models",
        headers={"Authorization": f"Bearer {chave}"},
        timeout=30.0,
    )
    assert resposta.status_code == 200, (
        f"{base_url}/models respondeu {resposta.status_code}: URL incorreta ou chave inválida"
    )
