# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da Ferramenta de Transferência (HandoffTool) — ferramentas/transferencia.py | sha256:6c256c67
"""Testes da Ferramenta de Transferência (HandoffTool) — ferramentas/transferencia.py

Cobertura:
- Registro no ToolBus
- Criação de sub-sessão
- Passagem de contexto
- Retorno de resultado
- Validação de destino
- Isolamento por tenant
"""

from django.test import TestCase


class TesteFerramentaTransferencia(TestCase):
    """Testa a ferramenta de transferência entre agentes."""

    def testa_ferramenta_registrada(self):
        """HandoffTool deve estar registrada no ToolBus."""
        from ferramentas.toolbus import nomes_disponiveis
        from ferramentas.transferencia import _registrar_no_toolbus

        # Garantir que está registrada
        _registrar_no_toolbus()
        nomes = nomes_disponiveis()
        self.assertIn("transferencia", nomes)

    def testa_esquema_valido(self):
        """Esquema Pydantic deve aceitar campos obrigatórios."""
        from ferramentas.transferencia import EsquemaTransferencia

        esquema = EsquemaTransferencia(
            destino="agente-destino",
            mensagem="Pesquise sobre IA",
        )
        self.assertEqual(esquema.destino, "agente-destino")
        self.assertEqual(esquema.mensagem, "Pesquise sobre IA")

    def testa_esquema_com_contexto(self):
        """Esquema deve aceitar contexto opcional."""
        from ferramentas.transferencia import EsquemaTransferencia

        esquema = EsquemaTransferencia(
            destino="agente-destino",
            mensagem="Pesquise",
            contexto={"tema": "IA generativa"},
        )
        self.assertEqual(esquema.contexto, {"tema": "IA generativa"})

    def testa_esquema_requer_destino(self):
        """Destino é obrigatório."""
        from pydantic import ValidationError

        from ferramentas.transferencia import EsquemaTransferencia

        with self.assertRaises(ValidationError):
            EsquemaTransferencia(mensagem="Olá")

    def testa_esquema_requer_mensagem(self):
        """Mensagem é obrigatória."""
        from pydantic import ValidationError

        from ferramentas.transferencia import EsquemaTransferencia

        with self.assertRaises(ValidationError):
            EsquemaTransferencia(destino="agente-destino")


class TesteExecucaoTransferencia(TestCase):
    """Testa a execução da transferência."""

    def setUp(self):
        """Cria fixtures para os testes."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.department = Department.objects.create(tenant=self.tenant, name="Dept Teste")
        self.user = User.objects.create_user(username="teste", password="teste123")
        self.employee = Employee.objects.create(
            user=self.user,
            department=self.department,
            is_tenant_admin=True,
        )
        self.agente_origem = AgentTemplate.objects.create(
            name="Agente Origem",
            department=self.department,
            gates_config={},
        )
        self.agente_destino = AgentTemplate.objects.create(
            name="Agente Destino",
            department=self.department,
            persona_prompt="Você é um pesquisador.",
            gates_config={},
        )

    def testa_cria_sub_sessao(self):
        """Transferência deve criar sub-sessão com parent."""
        from unittest.mock import patch

        from ferramentas.transferencia import executar_transferencia

        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.return_value = {
                "resposta": "Olá! Sou o agente destino.",
                "modelo_usado": "gpt-4o-mini",
            }
            resultado = executar_transferencia(
                destino="Agente Destino",
                mensagem="Pesquise sobre IA",
                contexto={},
                tenant_id=str(self.tenant.id),
                department_id=str(self.department.id),
                employee_id=str(self.employee.id),
                sessao_pai_id=None,
            )

            self.assertEqual(resultado["status"], "ok")
            self.assertIn("resultado", resultado)

    def testa_retorna_resultado(self):
        """Transferência deve retornar resultado do agente destino."""
        from unittest.mock import patch

        from ferramentas.transferencia import executar_transferencia

        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.return_value = {
                "resposta": "Resultado da pesquisa",
                "modelo_usado": "gpt-4o-mini",
            }
            resultado = executar_transferencia(
                destino="Agente Destino",
                mensagem="Olá",
                contexto={},
                tenant_id=str(self.tenant.id),
                department_id=str(self.department.id),
                employee_id=str(self.employee.id),
                sessao_pai_id=None,
            )

            self.assertEqual(resultado["status"], "ok")
            self.assertIn("resultado", resultado)

    def testa_erro_destino_inexistente(self):
        """Destino inexistente deve retornar erro claro."""
        from ferramentas.transferencia import executar_transferencia

        resultado = executar_transferencia(
            destino="Agente Inexistente",
            mensagem="Olá",
            contexto={},
            tenant_id=str(self.tenant.id),
            department_id=str(self.department.id),
            employee_id=str(self.employee.id),
            sessao_pai_id=None,
        )

        self.assertEqual(resultado["status"], "erro")
        self.assertIn("erro", resultado)

    def testa_isolamento_tenant(self):
        """Não deve transferir para agente de outro tenant."""
        from agente_runtime.models import AgentTemplate
        from ferramentas.transferencia import executar_transferencia
        from multi_tenant.models import Department
        from multi_tenant.models import Tenant as TenantModel

        tenant2 = TenantModel.objects.create(name="Tenant 2")
        dept2 = Department.objects.create(tenant=tenant2, name="Dept 2")
        agente_outro = AgentTemplate.objects.create(
            name="Agente Outro Tenant",
            department=dept2,
            gates_config={},
        )

        resultado = executar_transferencia(
            destino="Agente Outro Tenant",
            mensagem="Olá",
            contexto={},
            tenant_id=str(self.tenant.id),
            department_id=str(self.department.id),
            employee_id=str(self.employee.id),
            sessao_pai_id=None,
        )

        # Deve falhar por isolamento
        self.assertEqual(resultado["status"], "erro")
