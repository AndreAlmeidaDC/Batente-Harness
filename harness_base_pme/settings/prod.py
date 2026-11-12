# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do ambiente de produção. | sha256:5e0a0f34
"""Configuração do ambiente de produção.

Aplica as regras de endurecimento de ``_producao`` e **falha no startup**
quando a configuração é insegura (chave fraca, hosts curinga, SQLite ou
senha trivial). O objetivo é nunca abrir um servidor com as credenciais de
exemplo do repositório.
"""

from ._producao import *  # noqa: F401,F403
from ._producao import checar_producao
from .base import *  # noqa: F401,F403
from .base import (
    DATABASES,
    SANDBOX_PROVIDER,
    VAULT_MODE,
)  # import explícito: F405 se vier do star import

# Valor herdado do base (reflete o env DEBUG) — o guard abaixo recusa DEBUG=True.
_DEBUG_AMB = DEBUG

DEBUG = False

# O app espera TLS terminado por um proxy na frente (SECURE_PROXY_SSL_HEADER).
# Sem proxy, o Compose puro é HTTP e TODO request vira 301 para https — por isso
# o redirecionamento é configurável, com default LIGADO (não se perde a garantia).
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)

checar_producao(
    secret_key=SECRET_KEY,
    allowed_hosts=ALLOWED_HOSTS,
    databases=DATABASES["default"],
    debug_ambiente=_DEBUG_AMB,
    sandbox_provider=SANDBOX_PROVIDER,
    vault_mode=VAULT_MODE,
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "harness_base_pme.settings.base.JSONFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}
