# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/patterns.py — detecção de tipos, PII e formatos. | sha256:2d7a2ff3
"""Testes para tratamento/patterns.py — detecção de tipos, PII e formatos."""

import pytest

from plugin.nativos.data_scientist.tratamento.patterns import (
    detectar_pii,
    eh_formato_br,
    eh_formato_us,
    eh_numero,
    eh_data,
    eh_moeda,
    eh_porcentagem,
    normalizar_coluna,
    CPF_QUALQUER,
    EMAIL,
    TELEFONE_BR,
    CNPJ,
    CEP,
    DATA_ISO,
    DATA_BR,
)


# ── PII Detection ────────────────────────────────────────────────────


class TestDetectarPii:
    def test_cpf_sem_mascara(self):
        assert detectar_pii("12345678901") == ["CPF"]

    def test_cpf_com_mascara(self):
        assert detectar_pii("123.456.789-01") == ["CPF"]

    def test_email(self):
        assert detectar_pii("user@example.com") == ["EMAIL"]

    def test_telefone_formatado(self):
        assert detectar_pii("(11) 91234-5678") == ["TELEFONE"]

    def test_cnpj(self):
        assert detectar_pii("12.345.678/0001-90") == ["CNPJ"]

    def test_cep(self):
        assert detectar_pii("01310-100") == ["CEP"]

    def test_multiplos_pii(self):
        texto = "CPF 12345678901 e email user@test.com"
        result = detectar_pii(texto)
        assert "CPF" in result
        assert "EMAIL" in result

    def test_sem_pii(self):
        assert detectar_pii("esta é uma frase normal") == []

    def test_valor_numerico_nao_e_pii(self):
        assert detectar_pii("12345") == []


# ── Números ──────────────────────────────────────────────────────────


class TestEhFormatoBr:
    def test_formato_br(self):
        assert eh_formato_br("1.234,56") is True

    def test_formato_br_negativo(self):
        assert eh_formato_br("-1.234,56") is True

    def test_formato_us(self):
        assert eh_formato_us("1,234.56") is True

    def test_formato_us_negativo(self):
        assert eh_formato_us("-1,234.56") is True

    def test_numero_simples(self):
        assert eh_numero("1234.56") is True

    def test_numero_simples_virgula(self):
        assert eh_numero("1234,56") is True

    def test_texto_nao_e_numero(self):
        assert eh_numero("abc") is False

    def test_moeda_eh_numero(self):
        assert eh_numero("R$ 1.234,56") is False  # tem símbolo, mas detectamos separado

    def test_porcentagem(self):
        assert eh_formato_br("50,5%") is False  # tem %, formato não é BR puro


# ── Datas ────────────────────────────────────────────────────────────


class TestEhData:
    def test_data_iso(self):
        assert eh_data("2024-01-15") is True

    def test_data_iso_barra(self):
        assert eh_data("2024/01/15") is True

    def test_data_br(self):
        assert eh_data("15/01/2024") is True

    def test_data_br_traco(self):
        assert eh_data("15-01-2024") is True

    def test_texto_nao_e_data(self):
        assert eh_data("abc") is False

    def test_numero_nao_e_data(self):
        assert eh_data("12345") is False


# ── Moeda ────────────────────────────────────────────────────────────


class TestEhMoeda:
    def test_real(self):
        assert eh_moeda("R$ 100") is True

    def test_dolar(self):
        assert eh_moeda("$100") is True

    def test_euro(self):
        assert eh_moeda("€100") is True

    def test_texto_sem_moeda(self):
        assert eh_moeda("preço") is False


# ── Porcentagem ──────────────────────────────────────────────────────


class TestEhPorcentagem:
    def test_porcentagem_simples(self):
        assert eh_porcentagem("50%") is True

    def test_porcentagem_decimal(self):
        assert eh_porcentagem("50,5%") is True

    def test_texto_nao_e_porcentagem(self):
        assert eh_porcentagem("50") is False


# ── Normalização ─────────────────────────────────────────────────────


class TestNormalizarColuna:
    def test_lower(self):
        assert normalizar_coluna("Nome") == "nome"

    def test_espacos(self):
        assert normalizar_coluna("Nome Completo") == "nome_completo"

    def test_hifens(self):
        assert normalizar_coluna("data-inicio") == "data_inicio"

    def test_whitespace(self):
        assert normalizar_coluna("  nome  ") == "nome"


# ── Regex compilação ─────────────────────────────────────────────────


class TestRegexCompiled:
    def test_cpf_match(self):
        assert CPF_QUALQUER.search("12345678901") is not None

    def test_email_match(self):
        assert EMAIL.search("user@example.com") is not None

    def test_telefone_match(self):
        assert TELEFONE_BR.search("(11) 91234-5678") is not None

    def test_cnpj_match(self):
        assert CNPJ.search("12.345.678/0001-90") is not None

    def test_cep_match(self):
        assert CEP.search("01310-100") is not None

    def test_data_iso_match(self):
        assert DATA_ISO.search("2024-01-15") is not None

    def test_data_br_match(self):
        assert DATA_BR.search("15/01/2024") is not None
