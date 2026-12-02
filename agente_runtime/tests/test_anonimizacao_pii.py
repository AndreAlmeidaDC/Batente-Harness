# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para anonimização de dados pessoais antes de enviar para modelos LLM. | sha256:d63d2153
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: anonimização PII antes do LLM | sha256:pendente
"""Testes TDD para anonimização de dados pessoais antes de enviar para modelos LLM.

Cobre: detecção de CPF, CNPJ, email, telefone, CEP, nome; máscara reversível
por sessão; integração com guardrails da Política de IA; fail-closed quando
anonimização obrigatória está ativa e provedor é externo.
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestDetectacaoPII(TestCase):
    """Detecção de dados pessoais em texto retornado por tools."""

    @pytest.mark.django_db
    def test_detecta_cpf(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "O CPF do cliente é 111.444.777-35"
        resultado = detectar_pii(texto)
        assert any(item["tipo"] == "cpf" for item in resultado)

    @pytest.mark.django_db
    def test_detecta_cnpj(self):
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
    def test_texto_sem_pii_retorna_lista_vazia(self):
        from agente_runtime.services.anonimizacao import detectar_pii

        texto = "O faturamento do trimestre cresceu 15%."
        resultado = detectar_pii(texto)
        assert resultado == []


class TestMascaracaoReversivel(TestCase):
    """Máscara deve ser reversível dentro da sessão para exibição interna."""

    @pytest.mark.django_db
    def test_mascarar_e_desmascarar_cpf(self):
        from agente_runtime.services.anonimizacao import desmascarar_pii, mascarar_pii

        sessao_id = "sessao-teste-123"
        tenant_id = "tenant-teste"
        texto = "CPF: 111.444.777-35"

        mascarado, mapa = mascarar_pii(texto, sessao_id, tenant_id)
        assert "111.444.777-35" not in mascarado
        assert "[CPF" in mascarado or "[PII" in mascarado

        original = desmascarar_pii(mascarado, sessao_id, tenant_id, mapa)
        assert "111.444.777-35" in original

    @pytest.mark.django_db
    def test_mascaracao_nao_vaza_para_outra_sessao(self):
        from agente_runtime.services.anonimizacao import desmascarar_pii, mascarar_pii

        tenant_id = "tenant-teste"
        texto = "CPF: 111.444.777-35"

        mascarado_a, mapa_a = mascarar_pii(texto, "sessao-a", tenant_id)
        mascarado_b, mapa_b = mascarar_pii(texto, "sessao-b", tenant_id)

        # Chaves de sessão diferentes não devem desmascarar corretamente
        original_a = desmascarar_pii(mascarado_a, "sessao-a", tenant_id, mapa_a)
        assert "111.444.777-35" in original_a

        # Tentar desmascarar sessao-a com mapa de sessao-b deve falhar ou não conter original
        original_cruzado = desmascarar_pii(mascarado_a, "sessao-a", tenant_id, mapa_b)
        assert "111.444.777-35" not in original_cruzado


class TestGuardrailAnonimizacao(TestCase):
    """Guardrail de anonimização aplicado no ciclo ReAct."""

    @pytest.mark.django_db
    def test_bloqueia_pii_quando_anonimizacao_obrigatoria_e_provedor_externo(self):
        from agente_runtime.grafo.politica_guardrails import verificar_dados_sensiveis

        estado = {
            "politica_ia": {
                "anonimizacao_obrigatoria": True,
                "dados_sensiveis_externo_permitido": False,
            }
        }

        ok, motivo = verificar_dados_sensiveis(
            estado, contem_dados_sensiveis=True, provedor_externo=True
        )
        assert not ok
        assert (
            "não está permitido" in motivo.lower() or "anonimização obrigatória" in motivo.lower()
        )

    @pytest.mark.django_db
    def test_permite_pii_quando_anonimizacao_nao_obrigatoria(self):
        from agente_runtime.grafo.politica_guardrails import verificar_dados_sensiveis

        estado = {
            "politica_ia": {
                "anonimizacao_obrigatoria": False,
                "dados_sensiveis_externo_permitido": True,
            }
        }

        ok, motivo = verificar_dados_sensiveis(
            estado, contem_dados_sensiveis=True, provedor_externo=True
        )
        assert ok

    @pytest.mark.django_db
    def test_bloqueia_pii_sem_politica_ativa_fail_closed(self):
        from agente_runtime.grafo.politica_guardrails import verificar_dados_sensiveis

        estado = {"politica_ia": {}}

        ok, motivo = verificar_dados_sensiveis(
            estado, contem_dados_sensiveis=True, provedor_externo=True
        )
        assert not ok


class TestIntegracaoAnonimizacaoPipeline(TestCase):
    """Integração: tool retorna PII → anonimiza → vai para LLM."""

    @pytest.mark.django_db
    def test_tool_retornando_cpf_eh_anonimizado_antes_do_llm(self):
        from agente_runtime.services.anonimizacao import anonimizar_para_llm

        sessao_id = "sessao-teste"
        tenant_id = "tenant-teste"
        texto_tool = "Cliente: João Silva, CPF 111.444.777-35, email joao@empresa.com"

        resultado = anonimizar_para_llm(texto_tool, sessao_id, tenant_id)
        assert "111.444.777-35" not in resultado["texto_anonimizado"]
        assert "joao@empresa.com" not in resultado["texto_anonimizado"]
        assert "mapa_desmascaramento" in resultado
        assert resultado["tem_pii"] is True
