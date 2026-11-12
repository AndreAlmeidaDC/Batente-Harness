# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para ClaudeCodeAdapter. | sha256:cf2a76c3
"""Testes para ClaudeCodeAdapter."""

import json
import tempfile
from pathlib import Path

from django.test import TestCase

from plugin.services.claude_adapter import ClaudeCodeAdapter


class ClaudeCodeAdapterTest(TestCase):
    """Testes para o adapter de plugins Claude Code."""

    def setUp(self):
        """Configura ambiente de teste."""
        self.temp_dir = tempfile.mkdtemp()
        self.plugin_dir = Path(self.temp_dir) / "test-plugin"
        self.plugin_dir.mkdir()

    def tearDown(self):
        """Limpa arquivos temporários."""
        import shutil

        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_manifest(self, manifest: dict):
        """Cria um manifest.json no diretório do plugin."""
        manifest_path = self.plugin_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def _create_skill(self, name: str, description: str = ""):
        """Cria uma skill no diretório do plugin."""
        skill_dir = self.plugin_dir / "skills" / name
        skill_dir.mkdir(parents=True)
        skill_md = skill_dir / "SKILL.md"
        content = f"---\ndescription: {description}\n---\n\n# {name}\n\nSkill content."
        skill_md.write_text(content, encoding="utf-8")

    def test_validate_plugin_dir_not_exists(self):
        """Testa validação com diretório inexistente."""
        adapter = ClaudeCodeAdapter("/nonexistent/path")
        self.assertFalse(adapter.validate_plugin_dir())
        self.assertIn("não encontrado", adapter.errors[0])

    def test_validate_plugin_dir_no_manifest(self):
        """Testa validação sem manifest."""
        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        self.assertFalse(adapter.validate_plugin_dir())
        self.assertIn("Manifest não encontrado", adapter.errors[0])

    def test_validate_plugin_dir_invalid_json(self):
        """Testa validação com JSON inválido."""
        manifest_path = self.plugin_dir / "manifest.json"
        manifest_path.write_text("not json", encoding="utf-8")

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        self.assertFalse(adapter.validate_plugin_dir())
        self.assertIn("inválido", adapter.errors[0])

    def test_validate_plugin_dir_valid(self):
        """Testa validação com plugin válido."""
        self._create_manifest(
            {
                "name": "test-plugin",
                "version": "1.0.0",
                "description": "Test plugin",
            }
        )

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        self.assertTrue(adapter.validate_plugin_dir())

    def test_validate_plugin_dir_claude_plugin_format(self):
        """Testa validação com formato .claude-plugin/plugin.json."""
        claude_dir = self.plugin_dir / ".claude-plugin"
        claude_dir.mkdir()
        plugin_json = claude_dir / "plugin.json"
        plugin_json.write_text(
            json.dumps(
                {
                    "name": "test-plugin",
                    "version": "1.0.0",
                }
            ),
            encoding="utf-8",
        )

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        self.assertTrue(adapter.validate_plugin_dir())

    def test_extract_skills(self):
        """Testa extração de skills."""
        self._create_manifest({"name": "test-plugin"})
        self._create_skill("hello", "Greet the user")
        self._create_skill("goodbye", "Say goodbye")

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        adapter.validate_plugin_dir()
        skills = adapter.extract_skills()

        self.assertEqual(len(skills), 2)
        names = [s["name"] for s in skills]
        self.assertIn("hello", names)
        self.assertIn("goodbye", names)

    def test_extract_skills_empty(self):
        """Testa extração quando não há skills."""
        self._create_manifest({"name": "test-plugin"})

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        adapter.validate_plugin_dir()
        skills = adapter.extract_skills()

        self.assertEqual(len(skills), 0)

    def test_extract_hooks(self):
        """Testa extração de hooks."""
        self._create_manifest({"name": "test-plugin"})

        hooks_dir = self.plugin_dir / "hooks"
        hooks_dir.mkdir()
        hooks_file = hooks_dir / "hooks.json"
        hooks_file.write_text(
            json.dumps(
                {
                    "hooks": {
                        "PostToolUse": [
                            {
                                "matcher": "Write|Edit",
                                "type": "command",
                                "command": "echo 'tool used'",
                            }
                        ]
                    }
                }
            ),
            encoding="utf-8",
        )

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        adapter.validate_plugin_dir()
        hooks = adapter.extract_hooks()

        self.assertEqual(len(hooks), 1)
        self.assertEqual(hooks[0]["event"], "PostToolUse")

    def test_extract_mcp_servers(self):
        """Testa extração de MCP servers."""
        self._create_manifest({"name": "test-plugin"})

        mcp_file = self.plugin_dir / ".mcp.json"
        mcp_file.write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "my-server": {
                            "command": "npx",
                            "args": ["@company/mcp-server"],
                        }
                    }
                }
            ),
            encoding="utf-8",
        )

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        adapter.validate_plugin_dir()
        mcp_servers = adapter.extract_mcp_servers()

        self.assertEqual(len(mcp_servers), 1)
        self.assertEqual(mcp_servers[0]["name"], "my-server")

    def test_get_plugin_info(self):
        """Testa extração de informações do plugin."""
        self._create_manifest(
            {
                "name": "test-plugin",
                "displayName": "Test Plugin",
                "version": "2.0.0",
                "description": "A test plugin",
                "author": {"name": "Test Author"},
                "license": "MIT",
            }
        )

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        adapter.validate_plugin_dir()
        info = adapter.get_plugin_info()

        self.assertEqual(info["name"], "test-plugin")
        self.assertEqual(info["display_name"], "Test Plugin")
        self.assertEqual(info["version"], "2.0.0")
        self.assertEqual(info["author"], "Test Author")
        self.assertEqual(info["license"], "MIT")

    def test_install_plugin(self):
        """Testa instalação completa do plugin."""
        self._create_manifest(
            {
                "name": "test-plugin",
                "version": "1.0.0",
                "description": "Test plugin",
            }
        )
        self._create_skill("hello", "Greet the user")

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        success, message = adapter.install()

        self.assertTrue(success)
        self.assertIn("test-plugin", message)
        self.assertIn("1 skills", message)

        # Verificar se foi criado no banco
        from plugin.models import Plugin

        plugin = Plugin.objects.get(name="test-plugin")
        self.assertEqual(plugin.version, "1.0.0")

    def test_install_plugin_already_exists(self):
        """Testa instalação de plugin que já existe."""
        from plugin.models import Plugin

        Plugin.objects.create(name="test-plugin", version="1.0.0")

        self._create_manifest({"name": "test-plugin", "version": "2.0.0"})

        adapter = ClaudeCodeAdapter(str(self.plugin_dir))
        success, message = adapter.install()

        self.assertFalse(success)
        self.assertIn("já está instalado", message)
