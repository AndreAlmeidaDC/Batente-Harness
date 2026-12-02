# TRACE: 008-alta-coesao-baixo-acoplamento | Vault: mock recusado fora de desenvolvimento (T176). | sha256:87b7c369
"""Vault: mock recusado fora de desenvolvimento (T176).

O modo mock grava a chave Fernet ao lado do token em ``.vault/``. Em
produção ele precisa falhar alto, e um ``VAULT_MODE`` desconhecido não pode
cair silenciosamente no mock.
"""

import pytest
from django.test import override_settings

from billing_byok.services.vault import (
    VaultIndisponivel,
    VaultMock,
    obter_adaptador_vault,
)


@override_settings(VAULT_MODE="mock", SETTINGS_MODULE="harness_base_pme.settings.dev")
def test_mock_permitido_em_desenvolvimento():
    """No perfil dev o mock é o adaptador válido."""
    assert isinstance(obter_adaptador_vault(), VaultMock)


@override_settings(VAULT_MODE="mock", SETTINGS_MODULE="harness_base_pme.settings.prod")
def test_mock_recusado_em_producao():
    """No perfil prod o mock levanta erro em vez de guardar a chave em disco."""
    with pytest.raises(VaultIndisponivel) as erro:
        obter_adaptador_vault()

    mensagem = str(erro.value)
    assert "exclusivo de desenvolvimento" in mensagem
    assert "hashicorp" in mensagem


@override_settings(
    VAULT_MODE="hashicorp",
    VAULT_ADDR="",
    VAULT_TOKEN="",
    SETTINGS_MODULE="harness_base_pme.settings.prod",
)
def test_hashicorp_sem_config_falha_alto():
    """O modo de produção exige VAULT_ADDR/VAULT_TOKEN — sem eles, falha alto."""
    with pytest.raises(VaultIndisponivel, match="VAULT_ADDR"):
        obter_adaptador_vault()


@pytest.mark.parametrize(
    "modo",
    ["vault", "moco", "aws-secrets", "HASHICORP X"],
    ids=["outro", "typo", "aws", "typo-hashicorp"],
)
def test_modo_desconhecido_falha_alto(modo):
    """Nada de degradação silenciosa para o mock."""
    with pytest.raises(VaultIndisponivel) as erro:
        with override_settings(VAULT_MODE=modo, SETTINGS_MODULE="harness_base_pme.settings.dev"):
            obter_adaptador_vault()

    assert "VAULT_MODE desconhecido" in str(erro.value) or "hashicorp" in str(erro.value).lower()


@override_settings(VAULT_MODE="", SETTINGS_MODULE="harness_base_pme.settings.dev")
def test_modo_vazio_retorna_none_sem_vault():
    """``VAULT_MODE`` vazio é um estado válido: sem Vault, lê do .env.

    Não é "desconhecido" (que falha alto) — é a ausência explícita de
    Vault. A escrita de segredos nesse estado falha alto no serviço
    (``McpCredentialService.salvar_credencial``).
    """
    assert obter_adaptador_vault() is None


@override_settings(
    VAULT_MODE=" HASHICORP ",
    VAULT_ADDR="",
    VAULT_TOKEN="",
    SETTINGS_MODULE="harness_base_pme.settings.dev",
)
def test_modo_e_normalizado_antes_da_validacao():
    """Espaço/maiúsculas não transformam um modo válido em modo desconhecido."""
    # chega ao ramo hashicorp (modo válido) e só então falha por falta de config
    with pytest.raises(VaultIndisponivel, match="VAULT_ADDR"):
        obter_adaptador_vault()


@override_settings(VAULT_MODE="mock", SETTINGS_MODULE="harness_base_pme.settings.prod")
def test_todos_os_consumidores_passam_pelo_adaptador():
    """Roteador e modelos de provider obtêm o vault pelo mesmo portão."""
    from agente_runtime.grafo import modelo as modelo_agente
    from billing_byok.services import roteador

    assert modelo_agente.obter_adaptador_vault is obter_adaptador_vault
    assert roteador.obter_adaptador_vault is obter_adaptador_vault

    with pytest.raises(VaultIndisponivel):
        modelo_agente.obter_adaptador_vault()
