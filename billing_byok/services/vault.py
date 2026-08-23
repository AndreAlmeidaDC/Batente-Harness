"""Adaptadores de Vault para guarda de chaves de API.

Em desenvolvimento usa o modo mock (arquivo local criptografado via
Fernet). Em produção deve-se configurar o adaptador HashiCorp com tokens
e políticas de acesso.

A chave em texto claro nunca é registrada em logs, nunca é enviada ao
contexto do agente e nunca entra no filesystem da sandbox.
"""

import logging
import os

from django.conf import settings

logger = logging.getLogger(__name__)


class VaultBaseError(Exception):
    """Erro base do Vault."""


class VaultIndisponivel(VaultBaseError):
    """Vault indisponível ou sem permissão de acesso."""


class VaultRefInvalida(VaultBaseError):
    """Referência de segredo inválida."""


class VaultAdaptador:
    """Interface comum dos provedores de Vault."""

    def set_secret(self, tenant_id, provider, api_key):
        """Armazena uma chave e devolve a referência de Vault."""
        raise NotImplementedError

    def get_secret(self, vault_ref):
        """Lê uma chave a partir da referência de Vault."""
        raise NotImplementedError

    def rotate_secret(self, vault_ref, new_key):
        """Rotaciona a chave da referência."""
        raise NotImplementedError

    def revoke_secret(self, vault_ref):
        """Revoga a chave da referência."""
        raise NotImplementedError


class VaultMock(VaultAdaptador):
    """Adaptador de desenvolvimento: guarda chaves cifradas em disco local."""

    def _path(self, vault_ref):
        base = os.path.join(settings.BASE_DIR, ".vault")
        os.makedirs(base, exist_ok=True)
        return os.path.join(base, f"{vault_ref}.key")

    def set_secret(self, tenant_id, provider, api_key):
        from cryptography.fernet import Fernet

        import uuid

        ref = f"{tenant_id}:{provider}:{uuid.uuid4().hex[:12]}"
        key = Fernet.generate_key()
        f = Fernet(key)
        token = f.encrypt(api_key.encode("utf-8"))
        meta_path = self._path(ref) + ".meta"
        with open(self._path(ref), "wb") as fh, open(meta_path, "w") as mh:
            fh.write(token)
            mh.write(key.decode("utf-8"))
        logger.info("Chave guardada no vault mock para %s/%s", tenant_id, provider)
        return ref

    def get_secret(self, vault_ref):
        from cryptography.fernet import Fernet, InvalidToken

        try:
            with open(self._path(vault_ref), "rb") as fh, open(self._path(vault_ref) + ".meta") as mh:
                token = fh.read()
                key = mh.read().encode("utf-8")
            f = Fernet(key)
            return f.decrypt(token).decode("utf-8")
        except (FileNotFoundError, InvalidToken) as exc:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from exc

    def rotate_secret(self, vault_ref, new_key):
        self.set_secret(*vault_ref.split(":")[:2], new_key)

    def revoke_secret(self, vault_ref):
        try:
            os.remove(self._path(vault_ref))
            os.remove(self._path(vault_ref) + ".meta")
        except FileNotFoundError:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from None


def obter_adaptador_vault():
    """Retorna o adaptador de Vault conforme a configuração do ambiente."""
    modo = getattr(settings, "VAULT_MODE", "mock")
    if modo == "hashicorp":
        # TODO: implementar adaptador HashiCorp real com hvac (T010 prod).
        raise VaultIndisponivel("Adaptador HashiCorp ainda não configurado neste ambiente.")
    return VaultMock()