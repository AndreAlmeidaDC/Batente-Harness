# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para anonimização de dados pessoais antes de enviar para LLMs externos. | sha256:b5c59866
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: anonimização PII para LLM | sha256:pendente
"""Testes TDD para anonimização de dados pessoais antes de enviar para LLMs externos.

Cobre:
- Detecção de CPF, CNPJ, email, telefone, CEP, cartão de crédito
- Máscara reversível por sessão/tenant
- Integração com pipeline do agente (antes de enviar para LLM)
- Desanonimização apenas para exibição humana
- Isolamento por tenant
- Idempotência (mesmo valor gera mesmo token)
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestDetecaoPIICompleta(TestCase):
    """Detecção de todos os tipos de PII."""

    @pytest.mark.django_db
    def test_detecta_cpf_com_pontuacao(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "CPF: 111.444.777-35"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "cpf" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_cnpj_com_pontuacao(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "CNPJ: 12.345.678/0001-95"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "cnpj" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_email(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "Contato: joao.silva@empresa.com.br"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "email" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_telefone(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "Telefone: (11) 99999-8888"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "telefone" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_cep(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "CEP: 01310-100"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "cep" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_cartao_credito(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "Cartão: 1234 5678 9012 3456"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "cartao_credito" for item in resultado)

    @pytest.mark.django_db
    def test_texto_sem_pii_retorna_vazio(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "O faturamento do trimestre cresceu 15 porcento."
        resultado = detectar_pii(texto)
        assert resultado == []

    @pytest.mark.django_db
    def test_varios_tipos_no_mesmo_texto(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "Cliente João Silva, CPF 111.444.777-35, email joao@empresa.com"
        resultado = detectar_pii(texto)
        tipos = {item["tipo"] for item in resultado}
        assert "cpf" in tipos
        assert "email" in tipos


class TestAnonimizacaoReversivel(TestCase):
    """Máscara reversível por sessão/tenant."""

    @pytest.mark.django_db
    def test_mascarar_e_desmascarar_cpf(self):
        from agente_runtime.services.anonimizacao import desmascarar_pii, mascarar_pii

        sessao_id = "sessao-teste-123"
        tenant_id = "tenant-teste-123"
        texto = "CPF: 111.444.777-35"

        mascarado, mapa = mascarar_pii(texto, sessao_id, tenant_id)
        assert "111.444.777-35" not in mascarado
        assert "[CPF" in mascarado

        original = desmascarar_pii(mascarado, sessao_id, tenant_id, mapa)
        assert "111.444.777-35" in original

    @pytest.mark.django_db
    def test_isolamento_por_sessao(self):
        from agente_runtime.services.anonimizacao import desmascarar_pii, mascarar_pii

        sessao_a = "sessao-a"
        sessao_b = "sessao-b"
        tenant_id = "tenant-teste"
        texto = "CPF: 111.444.777-35"

        mascarado_a, mapa_a = mascarar_pii(texto, sessao_a, tenant_id)
        mascarado_b, mapa_b = mascarar_pii(texto, sessao_b, tenant_id)

        # Cada sessão tem seu próprio mapa
        original_a = desmascarar_pii(mascarado_a, sessao_a, tenant_id, mapa_a)
        assert "111.444.777-35" in original_a

        original_cruzado = desmascarar_pii(mascarado_a, sessao_a, tenant_id, mapa_b)
        assert "111.444.777-35" not in original_cruzado

    @pytest.mark.django_db
    def test_mesmo_valor_gera_mesmo_token(self):
        from agente_runtime.services.anonimizacao import mascarar_pii

        sessao_id = "sessao-teste"
        tenant_id = "tenant-teste"
        texto1 = "CPF: 111.444.777-35"
        texto2 = "CPF: 111.444.777-35"

        mascarado1, mapa1 = mascarar_pii(texto1, sessao_id, tenant_id)
        mascarado2, mapa2 = mascarar_pii(texto2, sessao_id, tenant_id)

        # Mesmo CPF deve gerar mesmo token
        assert mascarado1 == mascarado2


class TestIntegracaoPipelineLLM(TestCase):
    """Integração: tool retorna PII → anonimiza → vai para LLM."""

    @pytest.mark.django_db
    def test_tool_retornando_cpf_eh_anonimizado(self):
        from agente_runtime.services.anonimizacao import anonimizar_para_llm

        sessao_id = "sessao-teste"
        tenant_id = "tenant-teste"
        texto_tool = "Cliente: João Silva, CPF 111.444.777-35, email joao@empresa.com"

        resultado = anonimizar_para_llm(texto_tool, sessao_id, tenant_id)
        assert "111.444.777-35" not in resultado["texto_anonimizado"]
        assert "joao@empresa.com" not in resultado["texto_anonimizado"]
        assert resultado["tem_pii"] is True
        assert "mapa_desmascaramento" in resultado

    @pytest.mark.django_db
    def test_texto_sem_pii_passa_sem_mudanca(self):
        from agente_runtime.services.anonimizacao import anonimizar_para_llm

        sessao_id = "sessao-teste-sem-pii"
        tenant_id = "tenant-teste"
        texto = "O faturamento do trimestre cresceu 15 porcento."

        resultado = anonimizar_para_llm(texto, sessao_id, tenant_id)
        assert resultado["texto_anonimizado"] == texto
        assert resultado["tem_pii"] is False

    @pytest.mark.django_db
    def test_desmascarar_para_exibicao_humana(self):
        from agente_runtime.services.anonimizacao import desmascarar_pii, mascarar_pii

        sessao_id = "sessao-teste"
        tenant_id = "tenant-teste"
        texto = "CPF: 111.444.777-35"

        mascarado, mapa = mascarar_pii(texto, sessao_id, tenant_id)
        original = desmascarar_pii(mascarado, sessao_id, tenant_id, mapa)
        assert "111.444.777-35" in original
