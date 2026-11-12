# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T134 em tools REST e web: egress validado antes de qualquer HTTP. | sha256:0c936903
"""Testes da T134 em tools REST e web: egress validado antes de qualquer HTTP."""

from ferramentas.rest_bridge import _executar_rest
from ferramentas.tools_builtin import web_skill


def _exec(**kwargs):
    base = {
        "method": "GET",
        "headers": {},
        "body_template": "",
        "auth_type": "none",
        "auth_header": "Authorization",
        "auth_prefix": "Bearer",
        "response_mapping": "",
        "requires_approval": False,
    }
    base.update(kwargs)
    return _executar_rest(**base)


def test_rest_bloqueia_endpoint_de_metadata(db):
    resultado = _exec(url="http://169.254.169.254/latest/meta-data/")
    assert resultado["status"] == 403
    assert "egress" in resultado["erro"]


def test_rest_bloqueia_loopback_no_modo_estrito(db):
    resultado = _exec(url="http://127.0.0.1:8080/admin")
    assert resultado["status"] == 403
    assert "egress" in resultado["erro"]


def test_rest_bloqueia_rede_privada(db):
    resultado = _exec(url="http://10.0.0.5/api", method="POST", body_template="{}")
    assert resultado["status"] == 403


def test_web_skill_bloqueia_interno_sem_dns(db):
    """web_skill devolve erro amigável (domínio/loopback) sem sair da máquina."""
    resultado = web_skill("http://localhost:9000/")
    assert "erro" in resultado
    assert "loopback" in resultado["erro"]


def test_web_skill_ctx_none_nao_quebra(db):
    """ctx ausente não pode explodir (regressão do guard de session_id)."""
    resultado = web_skill("http://169.254.169.254/", ctx=None)
    assert "erro" in resultado
