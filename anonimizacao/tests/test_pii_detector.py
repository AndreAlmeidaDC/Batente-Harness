# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do detetor de PII (LGPD Art. 11). | sha256:967501e2
"""Testes do detetor de PII (LGPD Art. 11)."""

from anonimizacao.services.pii_detector import PIIDetector


def test_detecta_cpf():
    d = PIIDetector()
    achados = d.detectar("Meu CPF é 123.456.789-09")
    assert len(achados) == 1
    assert achados[0].tipo == "cpf"
    assert achados[0].valor == "123.456.789-09"
    assert achados[0].mascara == "***.***.***-XX"


def test_detecta_cnpj():
    d = PIIDetector()
    achados = d.detectar("CNPJ: 11.222.333/0001-44")
    assert len(achados) == 1
    assert achados[0].tipo == "cnpj"


def test_detecta_email():
    d = PIIDetector()
    achados = d.detectar("contato: joao@empresa.com")
    assert len(achados) == 1
    assert achados[0].tipo == "email"


def test_detecta_telefone():
    d = PIIDetector()
    achados = d.detectar("Ligue para (11) 98765-4321")
    assert len(achados) == 1
    assert achados[0].tipo == "telefone"


def test_tem_pii():
    d = PIIDetector()
    assert d.tem_pii("CPF 123.456.789-09") is True
    assert d.tem_pii("texto sem dados pessoais") is False


def test_detecta_multiplos():
    d = PIIDetector()
    achados = d.detectar("CPF 123.456.789-09 e email joao@empresa.com")
    assert len(achados) == 2


def test_sem_pii_retorna_vazio():
    d = PIIDetector()
    assert d.detectar("texto limpo") == []
