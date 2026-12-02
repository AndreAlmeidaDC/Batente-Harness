# TRACE: 008-alta-coesao-baixo-acoplamento | Item 1: o cofre local não pode gravar '':'' no nome do arquivo (Windows). | sha256:d3058513
"""Item 1: o cofre local não pode gravar ``:`` no nome do arquivo (Windows).

A referência ``tenant:provedor:id`` vira nome de arquivo em ``.vault/`` e o
Windows recusa ``:`` (``OSError 22``). O nome novo troca ``:`` por ``__`` e a
leitura ainda aceita o nome legado (Linux/macOS com chaves já salvas).
"""

import os

import pytest
from cryptography.fernet import Fernet
from django.test import override_settings

from billing_byok.services.vault import VaultMock, VaultRefInvalida


@pytest.fixture
def vault(tmp_path):
    """Adaptador mock apontado para um ``BASE_DIR`` descartável."""
    with override_settings(BASE_DIR=tmp_path):
        yield VaultMock()


def test_set_get_secret_com_dois_pontos(vault, tmp_path):
    """O ciclo completo funciona com uma referência cheia de ``:``."""
    ref = vault.set_secret("t-1", "openai", "sk-secreta")

    assert ":" in ref, "a referência devolvida mantém o formato legado"
    arquivos = list((tmp_path / ".vault").iterdir())
    assert arquivos, "as duas partes do segredo foram gravadas"
    assert all(":" not in arquivo.name for arquivo in arquivos)
    assert vault.get_secret(ref) == "sk-secreta"


def test_nome_do_arquivo_e_sanitizado(vault, tmp_path):
    """``:`` vira ``__`` no nome do arquivo (chave e meta)."""
    ref = vault.set_secret("t-1", "google", "g-chave")
    nome = ref.replace(":", "__")

    assert (tmp_path / ".vault" / f"{nome}.key").exists()
    assert (tmp_path / ".vault" / f"{nome}.key.meta").exists()


def test_get_secret_inexistente_levanta_erro(vault):
    with pytest.raises(VaultRefInvalida):
        vault.get_secret("nao:existe:xyz")


def test_revoke_secret_inexistente_levanta_erro(vault):
    with pytest.raises(VaultRefInvalida):
        vault.revoke_secret("nao:existe:xyz")


def test_revoke_secret_remove_o_nome_novo(vault, tmp_path):
    ref = vault.set_secret("t-1", "groq", "gsk-x")
    vault.revoke_secret(ref)

    assert not list((tmp_path / ".vault").iterdir())


@pytest.mark.skipif(os.name == "nt", reason="o Windows não aceita ':' (é o próprio bug)")
def test_get_secret_ler_nome_legado(tmp_path):
    """Chaves salvas antes da correção (nome com ``:``) continuam legíveis."""
    with override_settings(BASE_DIR=tmp_path):
        vault = VaultMock()
        ref = "t-9:openai:abcdef012345"
        key = Fernet.generate_key()
        base = tmp_path / ".vault"
        base.mkdir(exist_ok=True)
        (base / f"{ref}.key").write_bytes(Fernet(key).encrypt(b"chave-antiga"))
        (base / f"{ref}.key.meta").write_bytes(key)

        assert vault.get_secret(ref) == "chave-antiga"


@pytest.mark.skipif(os.name == "nt", reason="o Windows não aceita ':' (é o próprio bug)")
def test_revoke_secret_remove_nome_legado(tmp_path):
    """Revogar uma referência antiga limpa os arquivos com ``:``."""
    with override_settings(BASE_DIR=tmp_path):
        vault = VaultMock()
        ref = "t-9:groq:fedcba654321"
        key = Fernet.generate_key()
        base = tmp_path / ".vault"
        base.mkdir(exist_ok=True)
        (base / f"{ref}.key").write_bytes(Fernet(key).encrypt(b"x"))
        (base / f"{ref}.key.meta").write_bytes(key)

        vault.revoke_secret(ref)

        assert not list(base.iterdir())
