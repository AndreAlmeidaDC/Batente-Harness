"""Adaptadores de Vault para guarda de chaves de API.

Em desenvolvimento usa o modo mock (arquivo local cifrado via Fernet). O
modo mock **guarda a chave Fernet ao lado do token** — éofuscação de
desenvolvimento, não criptografia de produção. Por isso o mock é recusado
no perfil de produção (T176): qualquer modo desconhecido também falha alto,
em vez de cair silenciosamente no mock.

O modo ``hashicorp`` (produção) ainda depende do adaptador real com ``hvac``
(T010) e hoje falha com mensagem explícita.

A chave em texto claro nunca é registrada em logs, nunca é enviada ao
contexto do agente e nunca entra no filesystem da sandbox.
"""

import logging
import os

from django.conf import settings

logger = logging.getLogger(__name__)

MODOS_CONHECIDOS = ("mock", "hashicorp")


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
    """Adaptador de desenvolvimento: guarda chaves cifradas em disco local.

    A chave Fernet fica em ``<ref>.meta``, ao lado do token: quem tem acesso
    ao diretório recupera a chave. Serve para desenvolvimento e testes —
    em produção use o adaptador HashiCorp (T010/T176).

    O nome do arquivo troca ``:`` por ``__`` (o Windows recusa ``:`` no
    filesystem, item 1) e a leitura ainda aceita o nome legado para não
    perder chaves salvas em Linux/macOS.
    """

    def _path(self, vault_ref):
        """Caminho do arquivo da referência, seguro no Windows."""
        base = os.path.join(settings.BASE_DIR, ".vault")
        os.makedirs(base, exist_ok=True)
        return os.path.join(base, f"{vault_ref.replace(':', '__')}.key")

    def _path_legado(self, vault_ref):
        """Nome antigo (com ``:``) — somente fallback de leitura/revogação."""
        return os.path.join(settings.BASE_DIR, ".vault", f"{vault_ref}.key")

    def _candidatos(self, vault_ref):
        """Nome novo primeiro, legado depois (chaves salvas antes do fix)."""
        return (self._path(vault_ref), self._path_legado(vault_ref))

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

        erro_anterior: FileNotFoundError | None = None
        for caminho in self._candidatos(vault_ref):
            try:
                with open(caminho, "rb") as fh, open(caminho + ".meta") as mh:
                    token = fh.read()
                    key = mh.read().encode("utf-8")
            except FileNotFoundError as exc:
                erro_anterior = exc
                continue
            try:
                return Fernet(key).decrypt(token).decode("utf-8")
            except InvalidToken as exc:
                raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from exc
        raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from erro_anterior

    def rotate_secret(self, vault_ref, new_key):
        self.set_secret(*vault_ref.split(":")[:2], new_key)

    def revoke_secret(self, vault_ref):
        removidos = 0
        for caminho in self._candidatos(vault_ref):
            for alvo in (caminho, caminho + ".meta"):
                try:
                    os.remove(alvo)
                    removidos += 1
                except FileNotFoundError:
                    continue
        if not removidos:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")


def _exigir_modo_suportado(modo: str) -> None:
    """Recusa modo desconhecido em vez de cair silenciosamente no mock."""
    if modo not in MODOS_CONHECIDOS:
        raise VaultIndisponivel(
            f"VAULT_MODE desconhecido: {modo!r}. Valores aceitos: {', '.join(MODOS_CONHECIDOS)}."
        )


def _em_producao() -> bool:
    """Perfil de produção (delegado a `harness_base_pme.ambiente`)."""
    from harness_base_pme.ambiente import em_producao

    return em_producao()


def _recusar_mock_em_producao(modo: str) -> None:
    """Impede o modo mock no perfil de produção (T176)."""
    if modo == "mock" and _em_producao():
        raise VaultIndisponivel(
            "VAULT_MODE=mock é exclusivo de desenvolvimento: a chave Fernet é gravada "
            "ao lado do token em .vault/. Em produção configure o adaptador HashiCorp "
            "(T010) — segredos de tenant não podem ser guardados neste modo."
        )


def obter_adaptador_vault() -> VaultAdaptador:
    """Retorna o adaptador de Vault conforme a configuração do ambiente.

    Raises:
        VaultIndisponivel: se o modo for desconhecido, se for ``mock`` no
            perfil de produção ou se o adaptador HashiCorp ainda não estiver
            instalado.
    """
    modo = str(getattr(settings, "VAULT_MODE", "mock") or "").strip().lower()
    _exigir_modo_suportado(modo)
    _recusar_mock_em_producao(modo)
    if modo == "hashicorp":
        raise VaultIndisponivel(
            "Adaptador HashiCorp ainda não configurado neste ambiente (T010): "
            "instale hvac e implemente VaultHashicorp antes de usar em produção."
        )
    return VaultMock()
