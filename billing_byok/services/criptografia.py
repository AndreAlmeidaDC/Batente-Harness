# TRACE: 008-alta-coesao-baixo-acoplamento | Criptografia simétrica de chaves de API armazenadas no banco PostgreSQL. | sha256:f0e695c6
# TRACE: 012-chaves-cifradas-banco-magalu | Utilitário de criptografia de chaves de API no banco (Opção A). | sha256:pendente
"""Criptografia simétrica de chaves de API armazenadas no banco PostgreSQL.

Utiliza Fernet (AES-128 em CBC + HMAC-SHA256) com a chave derivada de
``settings.SECRET_KEY`` do Django, que já é a raiz de confiança do sistema.

A chave Fernet é derivada de forma determinística a partir da ``SECRET_KEY``,
não sendo armazenada em disco separadamente. Isso elimina a dependência de
Vault externo para isolamento de chaves por tenant.

Segurança:
- Chaves de API nunca ficam em texto claro no banco (apenas a versão cifrada).
- Isolamento por tenant: cada registro de ``TenantModelConfig`` /
  ``TenantByokConfig`` armazena sua própria chave cifrada.
- A ``SECRET_KEY`` já protege todo o Django (sessões, tokens de reset, etc.).
  Rotacioná-la exige re-cifrar todas as chaves armazenadas (procedimento manual).

LGPD:
- Cifragem em repouso atende ao requisito de proteção de dados (Art. 46).
- Dados ficam no próprio PostgreSQL do cliente (Brasil, se hospedado localmente).
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings


def _obter_chave_fernet() -> bytes:
    """Deriva a chave Fernet a partir da ``SECRET_KEY`` do Django.

    A SECRET_KEY é usada diretamente como semente para gerar uma chave Fernet
    de 32 bytes (URL-safe base64). Não é armazenada em disco separadamente.

    Returns:
        bytes: chave Fernet válida (32 bytes, base64-urlsafe sem padding).
    """
    secret = settings.SECRET_KEY.encode("utf-8")
    # Deriva 32 bytes determinísticos a partir da SECRET_KEY via SHA-256,
    # depois codifica em base64-urlsafe sem padding para obter a chave
    # Fernet de 44 caracteres (32 bytes -> 44 chars base64-urlsafe).
    derivada = hashlib.sha256(secret).digest()
    return base64.urlsafe_b64encode(derivada)


def cifrar(texto_plano: str) -> str:
    """Cifra um texto plano (chave de API) e retorna o texto cifrado em string.

    Args:
        texto_plano: chave de API em texto claro (ex: ``sk-proj-...``).

    Returns:
        str: texto cifrado (Fernet token, base64-urlsafe).
    """
    fernet = Fernet(_obter_chave_fernet())
    token = fernet.encrypt(texto_plano.encode("utf-8"))
    return token.decode("utf-8")


def decifrar(texto_cifrado: str) -> str:
    """Decifra um texto cifrado de volta para o texto plano original.

    Args:
        texto_cifrado: token Fernet gerado por :func:`cifrar`.

    Returns:
        str: texto plano original (chave de API).

    Raises:
        InvalidToken: se o texto cifrado for inválido, estiver corrompido
            ou foi cifrado com uma chave diferente (ex: SECRET_KEY rotacionada).
    """
    fernet = Fernet(_obter_chave_fernet())
    token = fernet.decrypt(texto_cifrado.encode("utf-8"))
    return token.decode("utf-8")
