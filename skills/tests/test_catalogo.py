"""Testes do Catálogo de Agentes — skills/catalogo.py

Cobertura:
- CRUD de catálogo
- Permissões (public/enterprise/department/private)
- Busca full-text
- Import/Export JSON
- Rating e downloads
- Categorias
"""

import json

import pytest
from django.test import TestCase


class TesteModeloCatalogo(TestCase):
    """Testa os modelos do catálogo."""

    def setUp(self):
        """Cria fixtures para os testes."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.department = Department.objects.create(
            tenant=self.tenant, name="Dept Teste"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            department=self.department,
            is_tenant_admin=True,
        )
        self.agente = AgentTemplate.objects.create(
            name="Agente Teste",
            department=self.department,
            gates_config={},
        )

    def testa_criar_categoria(self):
        """Deve criar categoria."""
        from skills.models import CatalogCategory

        cat = CatalogCategory.objects.create(
            nome="Vendas",
            slug="vendas",
            descricao="Agentes de vendas",
            icone="trending-up",
            tenant=self.tenant,
        )
        self.assertEqual(cat.nome, "Vendas")
        self.assertEqual(cat.slug, "vendas")

    def testa_criar_entrada_catalogo(self):
        """Deve criar entrada no catálogo."""
        from skills.models import AgentCatalogEntry

        entry = AgentCatalogEntry.objects.create(
            nome="Assistente de Vendas",
            descricao="Agente para equipe comercial",
            nivel="enterprise",
            tags=["vendas", "suporte"],
            template=self.agente,
            autor=self.employee,
            tenant=self.tenant,
        )
        self.assertEqual(entry.nome, "Assistente de Vendas")
        self.assertEqual(entry.nivel, "enterprise")
        self.assertEqual(entry.downloads, 0)
        self.assertEqual(entry.rating, 0)


class TestePermissoesCatalogo(TestCase):
    """Testa permissões de acesso ao catálogo."""

    def setUp(self):
        """Cria fixtures."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate
        from skills.models import AgentCatalogEntry

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.dept = Department.objects.create(
            tenant=self.tenant, name="Dept Teste"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            department=self.dept,
            is_tenant_admin=True,
        )
        self.agente = AgentTemplate.objects.create(
            name="Agente", department=self.dept, gates_config={}
        )
        # Criar entradas com diferentes níveis
        for nivel in ["public", "enterprise", "department", "private"]:
            AgentCatalogEntry.objects.create(
                nome=f"Agente {nivel}",
                descricao=f"Descrição {nivel}",
                nivel=nivel,
                template=self.agente,
                autor=self.employee,
                tenant=self.tenant,
            )

    def testa_lista_publicos(self):
        """Deve listar agentes públicos."""
        from skills.catalogo import listar_catalogo

        entries = listar_catalogo(
            tenant_id=str(self.tenant.id),
            nivel="public",
        )
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].nivel, "public")

    def testa_lista_enterprise(self):
        """Deve listar agentes enterprise do mesmo tenant."""
        from skills.catalogo import listar_catalogo

        entries = listar_catalogo(
            tenant_id=str(self.tenant.id),
            nivel="enterprise",
        )
        self.assertEqual(len(entries), 1)

    def testa_nao_lista_private_de_outro(self):
        """Não deve listar agentes private de outro usuário."""
        from skills.catalogo import listar_catalogo
        import uuid

        # Listar como outro usuário (UUID inválido)
        entries = listar_catalogo(
            tenant_id=str(self.tenant.id),
            nivel="private",
            employee_id=str(uuid.uuid4()),
        )
        # Não deve retornar o private (é de outro employee)
        self.assertEqual(len(entries), 0)


class TesteBuscaCatalogo(TestCase):
    """Testa busca full-text no catálogo."""

    def setUp(self):
        """Cria fixtures."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate
        from skills.models import AgentCatalogEntry

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.dept = Department.objects.create(
            tenant=self.tenant, name="Dept"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user, department=self.dept, is_tenant_admin=True
        )
        self.agente = AgentTemplate.objects.create(
            name="Agente", department=self.dept, gates_config={}
        )

        AgentCatalogEntry.objects.create(
            nome="Assistente de Vendas",
            descricao="Agente para equipe comercial",
            nivel="enterprise",
            tags=["vendas", "comercial"],
            template=self.agente,
            autor=self.employee,
            tenant=self.tenant,
        )
        AgentCatalogEntry.objects.create(
            nome="Suporte ao Cliente",
            descricao="Agente de atendimento",
            nivel="public",
            tags=["suporte", "atendimento"],
            template=self.agente,
            autor=self.employee,
            tenant=self.tenant,
        )

    def testa_busca_por_nome(self):
        """Deve encontrar por nome."""
        from skills.catalogo import buscar_catalogo

        resultados = buscar_catalogo("Vendas", tenant_id=str(self.tenant.id))
        self.assertGreater(len(resultados), 0)
        self.assertIn("Vendas", resultados[0].nome)

    def testa_busca_por_tag(self):
        """Deve encontrar por tag."""
        from skills.catalogo import buscar_catalogo

        resultados = buscar_catalogo("suporte", tenant_id=str(self.tenant.id))
        self.assertGreater(len(resultados), 0)

    def testa_busca_vazia(self):
        """Busca sem resultado deve retornar lista vazia."""
        from skills.catalogo import buscar_catalogo

        resultados = buscar_catalogo(
            "xyz123inexistente", tenant_id=str(self.tenant.id)
        )
        self.assertEqual(len(resultados), 0)


class TesteImportExportCatalogo(TestCase):
    """Testa importação e exportação JSON."""

    def setUp(self):
        """Cria fixtures."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate
        from skills.models import AgentCatalogEntry

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.dept = Department.objects.create(
            tenant=self.tenant, name="Dept"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user, department=self.dept, is_tenant_admin=True
        )
        self.agente = AgentTemplate.objects.create(
            name="Agente Teste",
            department=self.dept,
            persona_prompt="Você é um assistente.",
            gates_config={},
        )
        self.entry = AgentCatalogEntry.objects.create(
            nome="Agente Export",
            descricao="Para exportar",
            nivel="enterprise",
            tags=["teste"],
            template=self.agente,
            autor=self.employee,
            tenant=self.tenant,
        )

    def testa_exportar_json(self):
        """Deve exportar agente como JSON válido."""
        from skills.catalogo import exportar_catalogo

        dados = exportar_catalogo(str(self.entry.id))
        self.assertIn("versao", dados)
        self.assertIn("agente", dados)
        self.assertEqual(dados["agente"]["nome"], "Agente Teste")

    def testa_importar_json(self):
        """Deve importar agente a partir de JSON."""
        from skills.catalogo import importar_catalogo

        dados = {
            "versao": 1,
            "agente": {
                "nome": "Agente Importado",
                "descricao": "Importado via JSON",
                "blueprint": {},
                "ferramentas": [],
                "regras": [],
            },
        }
        resultado = importar_catalogo(
            dados,
            tenant_id=str(self.tenant.id),
            employee_id=str(self.employee.id),
        )
        self.assertIn("id", resultado)

    def testa_importar_json_invalido(self):
        """JSON inválido deve retornar erro."""
        from skills.catalogo import importar_catalogo

        resultado = importar_catalogo(
            {"versao": 1},  # Falta 'agente'
            tenant_id=str(self.tenant.id),
            employee_id=str(self.employee.id),
        )
        self.assertIn("erro", resultado)
