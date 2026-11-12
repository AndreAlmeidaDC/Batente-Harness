# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para models do app plugin. | sha256:260dbc35
"""Testes para models do app plugin."""

import json

from django.test import TestCase
from django.utils import timezone

from plugin.models import Plugin, PluginComponent, PluginTenantConfig, PluginAuditLog


class PluginModelTest(TestCase):
    """Testes para o model Plugin."""

    def test_create_plugin(self):
        """Testa criação de um plugin."""
        plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
            description="Plugin de teste",
            author="Test Author",
        )
        self.assertEqual(plugin.name, "test-plugin")
        self.assertEqual(plugin.version, "1.0.0")
        self.assertEqual(plugin.status, "INSTALLED")
        self.assertTrue(plugin.is_enabled)

    def test_plugin_str(self):
        """Testa representação string do plugin."""
        plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
        )
        self.assertIn("test-plugin", str(plugin))
        self.assertIn("1.0.0", str(plugin))

    def test_activate_plugin(self):
        """Testa ativação do plugin."""
        plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
        )
        plugin.activate()
        plugin.refresh_from_db()
        self.assertEqual(plugin.status, "ACTIVE")
        self.assertIsNotNone(plugin.activated_at)

    def test_deactivate_plugin(self):
        """Testa desativação do plugin."""
        plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
        )
        plugin.activate()
        plugin.deactivate()
        plugin.refresh_from_db()
        self.assertEqual(plugin.status, "INACTIVE")


class PluginComponentModelTest(TestCase):
    """Testes para o model PluginComponent."""

    def setUp(self):
        self.plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
        )

    def test_create_skill_component(self):
        """Testa criação de componente skill."""
        component = PluginComponent.objects.create(
            plugin=self.plugin,
            component_type="skill",
            name="test-skill",
            description="Skill de teste",
            skill_path="skills/test-skill/SKILL.md",
        )
        self.assertEqual(component.component_type, "skill")
        self.assertEqual(component.name, "test-skill")

    def test_create_hook_component(self):
        """Testa criação de componente hook."""
        component = PluginComponent.objects.create(
            plugin=self.plugin,
            component_type="hook",
            name="post-tool-use",
            description="Hook pós-execução",
            hook_event="PostToolUse",
        )
        self.assertEqual(component.component_type, "hook")
        self.assertEqual(component.hook_event, "PostToolUse")

    def test_create_mcp_component(self):
        """Testa criação de componente MCP server."""
        mcp_config = {
            "command": "npx",
            "args": ["@company/mcp-server"],
        }
        component = PluginComponent.objects.create(
            plugin=self.plugin,
            component_type="mcp_server",
            name="my-mcp-server",
            description="Servidor MCP de teste",
            mcp_config=mcp_config,
        )
        self.assertEqual(component.component_type, "mcp_server")
        self.assertEqual(component.mcp_config["command"], "npx")

    def test_component_str(self):
        """Testa representação string do componente."""
        component = PluginComponent.objects.create(
            plugin=self.plugin,
            component_type="skill",
            name="test-skill",
        )
        self.assertIn("test-plugin", str(component))
        self.assertIn("skill", str(component))
        self.assertIn("test-skill", str(component))


class PluginAuditLogModelTest(TestCase):
    """Testes para o model PluginAuditLog."""

    def setUp(self):
        self.plugin = Plugin.objects.create(
            name="test-plugin",
            version="1.0.0",
        )

    def test_create_audit_log(self):
        """Testa criação de log de auditoria."""
        log = PluginAuditLog.objects.create(
            plugin=self.plugin,
            action="PLUGIN_INSTALLED",
            details={"source": "claude_code"},
        )
        self.assertEqual(log.action, "PLUGIN_INSTALLED")
        self.assertEqual(log.details["source"], "claude_code")

    def test_audit_log_str(self):
        """Testa representação string do log."""
        log = PluginAuditLog.objects.create(
            plugin=self.plugin,
            action="PLUGIN_INSTALLED",
        )
        self.assertIn("Instalado", str(log))
        self.assertIn("test-plugin", str(log))
