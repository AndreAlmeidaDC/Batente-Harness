# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de integração para o sistema de plugins (feature 007). | sha256:b6059287
"""Testes de integração para o sistema de plugins (feature 007).

Cobre: instalação de plugin, ativação e uso via skill.
"""

from django.test import TestCase

from plugin.models import Plugin, PluginComponent


class PluginIntegracaoTestCase(TestCase):
    """Testes de integração do ciclo de vida de um plugin."""

    def test_instalar_e_ativar_plugin(self):
        """Deve ser possível instalar e ativar um plugin."""
        plugin = Plugin.objects.create(
            name="plugin-teste",
            version="1.0.0",
            description="Plugin de teste de integração",
            is_enabled=False,
        )
        self.assertFalse(plugin.is_enabled)

        plugin.is_enabled = True
        plugin.save()

        plugin_atualizado = Plugin.objects.get(pk=plugin.pk)
        self.assertTrue(plugin_atualizado.is_enabled)

    def test_adicionar_componente_ao_plugin(self):
        """Deve ser possível adicionar componentes a um plugin instalado."""
        plugin = Plugin.objects.create(
            name="plugin-componente",
            version="1.0.0",
            description="Plugin com componentes",
            is_enabled=True,
        )
        componente = PluginComponent.objects.create(
            plugin=plugin,
            name="componente-teste",
            component_type="skill",
        )
        self.assertEqual(componente.plugin, plugin)
        self.assertEqual(componente.component_type, "skill")
