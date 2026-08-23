"""Servico de credenciais MCP via Vault.

Encapsula o Vault existente (billing_byok.services.vault) para gerenciar
credenciais MCP de forma segura. Cada credencial e armazenada como um
segredo no Vault, com referencia no campo api_key_vault_ref do connector.
"""

import logging

from billing_byok.services.vault import obter_adaptador_vault

logger = logging.getLogger(__name__)


class McpCredentialService:
    """Gerencia credenciais MCP de forma segura via Vault."""

    def salvar_credencial(self, tenant_id: str, preset_nome: str, campo_nome: str, valor: str) -> str:
        """Salva uma credencial no Vault e retorna a referencia."""
        vault = obter_adaptador_vault()
        vault_ref = vault.set_secret(tenant_id, f"mcp_{preset_nome}_{campo_nome}", valor)
        logger.info("Credencial salva no Vault: tenant=%s preset=%s campo=%s", tenant_id, preset_nome, campo_nome)
        return vault_ref

    def obter_credencial(self, vault_ref: str) -> str:
        """Recupera o valor da credencial do Vault."""
        vault = obter_adaptador_vault()
        return vault.get_secret(vault_ref)

    def rotacionar_credencial(self, vault_ref: str, nova_key: str) -> None:
        """Atualiza a credencial no Vault."""
        vault = obter_adaptador_vault()
        vault.rotate_secret(vault_ref, nova_key)
        logger.info("Credencial rotacionada: ref=%s", vault_ref)

    def revogar_credencial(self, vault_ref: str) -> None:
        """Revoga/deleta a credencial do Vault."""
        vault = obter_adaptador_vault()
        vault.revoke_secret(vault_ref)
        logger.info("Credencial revogada: ref=%s", vault_ref)

    def injetar_env_vars(self, connector) -> dict[str, str]:
        """Injeta variaveis de ambiente para a sessao MCP.

        Recupera a API key do Vault e retorna como dict para injecao
        no processo STDIO ou cabecalho SSE.
        """
        if not connector.api_key_vault_ref:
            return {}
        try:
            valor = self.obter_credencial(connector.api_key_vault_ref)
            env_var = connector.preset_origin.api_key_env_var if connector.preset_origin else "API_KEY"
            return {env_var: valor}
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao injetar env vars para %s: %s", connector.name, exc)
            return {}

    def mascarar_credencial(self, vault_ref: str) -> str:
        """Retorna versao mascarada da credencial para exibicao na UI."""
        if not vault_ref:
            return ""
        try:
            valor = self.obter_credencial(vault_ref)
            if len(valor) <= 8:
                return "*" * len(valor)
            return f"{valor[:4]}...{valor[-4:]}"
        except Exception:  # noqa: BLE001
            return "***"


# Instancia singleton
credential_service = McpCredentialService()
