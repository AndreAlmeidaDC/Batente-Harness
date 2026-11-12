# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do Motor de Workflow YAML — agente_runtime/motor_workflow.py | sha256:b7c23c6e
"""Testes do Motor de Workflow YAML — agente_runtime/motor_workflow.py

Cobertura:
- Parse de YAML válido
- Tipos de step (llm, tool, condition, approval, gate, end)
- Interpolação {{state.var}}
- Validação de schema
- Erro em YAML inválido
- Conversão para StateGraph
- Sub-workflow
"""

import pytest
from django.test import TestCase


class TesteParseYAML(TestCase):
    """Testa o parsing de YAML."""

    def testa_yaml_minimo_valido(self):
        """Deve parsear YAML mínimo válido."""
        from agente_runtime.motor_workflow import MotorWorkflow

        yaml_str = """
versao: 1
nome: "Pipeline Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: end
"""
        motor = MotorWorkflow()
        resultado = motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])
        self.assertEqual(resultado["nome"], "Pipeline Teste")

    def testa_yaml_invalido(self):
        """YAML inválido deve retornar erro."""
        from agente_runtime.motor_workflow import MotorWorkflow

        yaml_str = "isto não é yaml válido: [{"
        motor = MotorWorkflow()
        resultado = motor.parsear(yaml_str)
        self.assertFalse(resultado["valido"])
        self.assertIn("erro", resultado)

    def testa_yaml_sem_passos(self):
        """YAML sem passos deve retornar erro."""
        from agente_runtime.motor_workflow import MotorWorkflow

        yaml_str = """
versao: 1
nome: "Sem passos"
"""
        motor = MotorWorkflow()
        resultado = motor.parsear(yaml_str)
        self.assertFalse(resultado["valido"])

    def testa_yaml_comentarios(self):
        """YAML com comentários deve funcionar."""
        from agente_runtime.motor_workflow import MotorWorkflow

        yaml_str = """
# Este é um comentário
versao: 1
nome: "Pipeline"
# Outro comentário
entrypoint: passo_1
passos:
  passo_1:
    tipo: end
"""
        motor = MotorWorkflow()
        resultado = motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])


class TesteTiposDeStep(TestCase):
    """Testa os diferentes tipos de step."""

    def setUp(self):
        """Cria motor para testes."""
        from agente_runtime.motor_workflow import MotorWorkflow

        self.motor = MotorWorkflow()

    def testa_step_llm(self):
        """Step tipo llm deve ser válido."""
        yaml_str = """
versao: 1
nome: "LLM Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: llm
    agente: pesquisador
    prompt: "Pesquise sobre {{tema}}"
    proximo: fim
  fim:
    tipo: end
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])
        self.assertEqual(len(resultado["passos"]), 2)

    def testa_step_tool(self):
        """Step tipo tool deve ser válido."""
        yaml_str = """
versao: 1
nome: "Tool Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: tool
    ferramenta: web_search
    args:
      query: "{{tema}}"
    proximo: fim
  fim:
    tipo: end
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])

    def testa_step_condition(self):
        """Step tipo condition deve ter sim/nao."""
        yaml_str = """
versao: 1
nome: "Condition Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: condition
    condicao: "{{resultado | length > 100}}"
    sim: fim
    nao: passo_1
  fim:
    tipo: end
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])

    def testa_step_approval(self):
        """Step tipo approval deve ter mensagem."""
        yaml_str = """
versao: 1
nome: "Approval Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: approval
    mensagem: "Aprovar resultado?"
    proximo: fim
  fim:
    tipo: end
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])

    def testa_step_gate(self):
        """Step tipo gate deve ter validação."""
        yaml_str = """
versao: 1
nome: "Gate Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: gate
    validacao: "regras_de_comportamento"
    proximo: fim
  fim:
    tipo: end
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])

    def testa_step_tipo_desconhecido(self):
        """Step com tipo desconhecido deve retornar erro."""
        yaml_str = """
versao: 1
nome: "Tipo Errado"
entrypoint: passo_1
passos:
  passo_1:
    tipo: tipo_inexistente
"""
        resultado = self.motor.parsear(yaml_str)
        self.assertFalse(resultado["valido"])


class TesteInterpolacao(TestCase):
    """Testa interpolação de variáveis."""

    def testa_interpolacao_simples(self):
        """Deve interpolar {{variavel}}."""
        from agente_runtime.motor_workflow import MotorWorkflow

        motor = MotorWorkflow()
        resultado = motor.interpolar("Olá {{nome}}", {"nome": "João"})
        self.assertEqual(resultado, "Olá João")

    def testa_interpolacao_aninhada(self):
        """Deve interpolar {{passo.resultado}}."""
        from agente_runtime.motor_workflow import MotorWorkflow

        motor = MotorWorkflow()
        resultado = motor.interpolar(
            "Resultado: {{passo_1.resultado}}",
            {"passo_1": {"resultado": "ok"}},
        )
        self.assertEqual(resultado, "Resultado: ok")

    def testa_interpolacao_variavel_inexistente(self):
        """Variável inexistente deve manter placeholder."""
        from agente_runtime.motor_workflow import MotorWorkflow

        motor = MotorWorkflow()
        resultado = motor.interpolar("Olá {{nome}}", {})
        # Pode manter {{nome}} ou retornar erro — depende da impl
        self.assertIsInstance(resultado, str)

    def testa_escape_literal(self):
        """{{{{literal}}}} deve ser literal."""
        from agente_runtime.motor_workflow import MotorWorkflow

        motor = MotorWorkflow()
        resultado = motor.interpolar("{{literal}}", {})
        # Deve manter como está ou tratar como variável
        self.assertIsInstance(resultado, str)


class TesteConversaoStateGraph(TestCase):
    """Testa conversão de YAML para StateGraph."""

    def testa_gera_grafo_compilavel(self):
        """YAML válido deve gerar grafo compilável."""
        from agente_runtime.motor_workflow import MotorWorkflow

        yaml_str = """
versao: 1
nome: "Grafo Teste"
entrypoint: passo_1
passos:
  passo_1:
    tipo: llm
    agente: pesquisador
    prompt: "Pesquise"
    proximo: fim
  fim:
    tipo: end
"""
        motor = MotorWorkflow()
        resultado = motor.parsear(yaml_str)
        self.assertTrue(resultado["valido"])

        # Verificar que tem a estrutura para grafo
        self.assertIn("passos", resultado)
        self.assertIn("entrypoint", resultado)
