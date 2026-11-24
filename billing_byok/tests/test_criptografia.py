# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de unidade do utilitário de criptografia de chaves de API no banco. | sha256:a9718ec4
# TRACE: 012-chaves-cifradas-banco-magalu | Teste de criptografia de chaves no banco (TT-01). | sha256:pendente
"""Testes de unidade do utilitário de criptografia de chaves de API no banco.

TDD: estes testes definem o comportamento esperado de `cifrar()` / `decifrar()`
antes da implementação do utilitário em `billing_byok/services/criptografia.py`.
"""

import pytest
from cryptography.fernet import InvalidToken

from billing_byok.services.criptografia import cifrar, decifrar


@pytest.mark.django_db(False)
class TestCifrarDecifrar:
    """Round-trip de cifragem/decifragem."""

    def test_cifrar_nao_retorna_texto_plano(self):
        """O texto cifrado nunca é igual ao texto original."""
        texto = "chave-secreta-de-api-12345"
        cifrado = cifrar(texto)
        assert cifrado != texto

    def test_decifrar_retorna_texto_original(self):
        """Decifrar o texto cifrado retorna o texto original."""
        texto = "sk-proj-abcdef1234567890"
        assert decifrar(cifrar(texto)) == texto

    def test_textos_diferentes_geram_cifrados_diferentes(self):
        """Textos diferentes produzem cifrados diferentes (Fernet usa nonce aleatório)."""
        assert cifrar("chave-um") != cifrar("chave-dois")

    def test_mesmo_texto_gera_cifrados_diferentes(self):
        """O mesmo texto cifrado duas vezes produz resultados diferentes (nonce aleatório)."""
        assert cifrar("mesma-chave") != cifrar("mesma-chave")

    def test_decifrar_texto_invalido_leva_excecao(self):
        """Texto que não é cifrado válido levanta exceção ao decifrar."""
        with pytest.raises(InvalidToken):
            decifrar("isso-nao-e-um-texto-cifrado-valido")

    def test_decifrar_string_vazia_leva_excecao(self):
        """String vazia não é um texto cifrado válido."""
        with pytest.raises(InvalidToken):
            decifrar("")

    def test_cifrar_string_vazia_produz_cifrado_valido(self):
        """Cifrar string vazia produz um cifrado que decifra de volta para vazio."""
        assert decifrar(cifrar("")) == ""
