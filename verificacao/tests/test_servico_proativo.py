# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para os verificadores proativos (qualidade, PII, custo, compliance) | sha256:0e942239
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos verificadores proativos e serviço de verificação | sha256:placeholder
"""Testes para os verificadores proativos (qualidade, PII, custo, compliance)
e para o ServicoVerificacaoProativa (ciclo de 3 com feedback progressivo)."""

from django.test import TestCase, override_settings
from verificacao.verificadores import (
    VerificadorQualidadeResposta,
    VerificadorPII,
    VerificadorCustoProximoLimite,
    VerificadorComplianceTenant,
    obter_verificador,
)
from verificacao.servico_proativo import ServicoVerificacaoProativa, FEEDBACK_POR_CICLO


class VerificadorQualidadeRespostaTest(TestCase):
    def test_resposta_valida_passa(self):
        v = VerificadorQualidadeResposta()
        status, detalhes = v.verificar("Esta é uma resposta completa e coerente.")
        self.assertEqual(status, "pass")

    def test_resposta_vazia_falha(self):
        v = VerificadorQualidadeResposta()
        status, _ = v.verificar("")
        self.assertEqual(status, "fail")

    def test_resposta_muito_curta_falha(self):
        v = VerificadorQualidadeResposta()
        status, _ = v.verificar("oi")
        self.assertEqual(status, "fail")


class VerificadorPIITest(TestCase):
    def test_sem_pii_passa(self):
        v = VerificadorPII()
        status, _ = v.verificar("O cliente comprou um produto.")
        self.assertEqual(status, "pass")

    def test_cpf_detectado_falha(self):
        v = VerificadorPII()
        status, detalhes = v.verificar("CPF: 123.456.789-09")
        self.assertEqual(status, "fail")
        self.assertIn("cpf", str(detalhes).lower())

    def test_email_detectado_falha(self):
        v = VerificadorPII()
        status, _ = v.verificar("Contato: usuario@exemplo.com")
        self.assertEqual(status, "fail")


class VerificadorCustoProximoLimiteTest(TestCase):
    def test_abaixo_de_90_passa(self):
        v = VerificadorCustoProximoLimite()
        status, _ = v.verificar({"custo": 5.0, "limite": 100.0})
        self.assertEqual(status, "pass")

    def test_acima_de_90_falha(self):
        v = VerificadorCustoProximoLimite()
        status, detalhes = v.verificar({"custo": 95.0, "limite": 100.0})
        self.assertEqual(status, "fail")
        self.assertIn("90%", detalhes.get("motivo", ""))

    def test_limite_zero_passa(self):
        v = VerificadorCustoProximoLimite()
        status, _ = v.verificar({"custo": 95.0, "limite": 0})
        self.assertEqual(status, "pass")


class VerificadorComplianceTenantTest(TestCase):
    def test_acao_nao_restrita_passa(self):
        v = VerificadorComplianceTenant()
        status, _ = v.verificar({"tenant_id": "1", "acao": "ler_dados"})
        self.assertEqual(status, "pass")

    def test_acao_restrita_sem_plano_falha(self):
        v = VerificadorComplianceTenant()
        status, _ = v.verificar({"tenant_id": "1", "acao": "sandbox:execute", "plano_ativo": False})
        self.assertEqual(status, "fail")

    def test_acao_restrita_com_plano_passa(self):
        v = VerificadorComplianceTenant()
        status, _ = v.verificar({"tenant_id": "1", "acao": "sandbox:execute", "plano_ativo": True})
        self.assertEqual(status, "pass")


class ServicoVerificacaoProativaTest(TestCase):
    def test_feedback_ciclo_1(self):
        """Ciclo 1: feedback com erro bruto."""
        servico = ServicoVerificacaoProativa()
        self.assertIn("{motivo}", FEEDBACK_POR_CICLO[1])

    def test_feedback_ciclo_2(self):
        """Ciclo 2: feedback com sugestão."""
        servico = ServicoVerificacaoProativa()
        self.assertIn("Sugestão", FEEDBACK_POR_CICLO[2])

    def test_feedback_ciclo_3(self):
        """Ciclo 3: feedback com escalação."""
        servico = ServicoVerificacaoProativa()
        self.assertIn("escalando", FEEDBACK_POR_CICLO[3].lower())

    def test_obter_verificador_desconhecido_retorna_none(self):
        self.assertIsNone(obter_verificador("tipo_inexistente"))

    def test_obter_verificador_conhecido(self):
        v = obter_verificador("pii_detectado")
        self.assertIsNotNone(v)
        self.assertEqual(v.tipo, "pii_detectado")
