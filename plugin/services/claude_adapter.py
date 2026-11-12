# TRACE: 008-alta-coesao-baixo-acoplamento | Adapter para parsear plugins no formato Claude Code. | sha256:d9cf5e20
"""Adapter para parsear plugins no formato Claude Code."""

import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ClaudeCodeAdapter:
    """Adapter que converte plugins do formato Claude Code para o formato do harness."""

    # Versão mínima suportada do manifest do Claude Code
    SUPPORTED_MANIFEST_VERSION = "1.0"

    def __init__(self, plugin_dir: str):
        """
        Inicializa o adapter com o diretório do plugin.

        Args:
            plugin_dir: Caminho para o diretório do plugin Claude Code
        """
        self.plugin_dir = Path(plugin_dir)
        self.manifest = None
        self.errors = []

    def validate_plugin_dir(self) -> bool:
        """
        Valida se o diretório contém um plugin Claude Code válido.

        Returns:
            True se válido, False caso contrário
        """
        self.errors = []

        # Verificar se o diretório existe
        if not self.plugin_dir.exists():
            self.errors.append(f"Diretório não encontrado: {self.plugin_dir}")
            return False

        # Verificar se há manifest.json ou .claude-plugin/plugin.json
        manifest_path = self._find_manifest()
        if not manifest_path:
            self.errors.append(
                "Manifest não encontrado. Esperado: manifest.json ou .claude-plugin/plugin.json"
            )
            return False

        # Tentar parsear o manifest
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                self.manifest = json.load(f)
        except json.JSONDecodeError as e:
            self.errors.append(f"Manifest JSON inválido: {e}")
            return False

        # Validar campos obrigatórios
        if not self._validate_manifest_fields():
            return False

        return True

    def _find_manifest(self) -> Path | None:
        """Encontra o arquivo de manifest no diretório do plugin."""
        # Opção 1: manifest.json na raiz
        root_manifest = self.plugin_dir / "manifest.json"
        if root_manifest.exists():
            return root_manifest

        # Opção 2: .claude-plugin/plugin.json
        claude_plugin_dir = self.plugin_dir / ".claude-plugin"
        if claude_plugin_dir.exists():
            plugin_json = claude_plugin_dir / "plugin.json"
            if plugin_json.exists():
                return plugin_json

        return None

    def _validate_manifest_fields(self) -> bool:
        """Valida os campos obrigatórios do manifest."""
        required_fields = ["name"]
        for field in required_fields:
            if field not in self.manifest:
                self.errors.append(f"Campo obrigatório ausente: {field}")
                return False

        # Validar nome (deve ser kebab-case, sem espaços)
        name = self.manifest.get("name", "")
        if " " in name:
            self.errors.append("Nome do plugin não deve conter espaços")
            return False

        return True

    def extract_skills(self) -> list[dict[str, Any]]:
        """
        Extrai skills do plugin Claude Code.

        Returns:
            Lista de dicts com informações das skills
        """
        if not self.manifest:
            return []

        skills = []

        # Procurar por skills/ ou commands/
        skills_dir = self.plugin_dir / "skills"
        commands_dir = self.plugin_dir / "commands"

        for scan_dir in [skills_dir, commands_dir]:
            if scan_dir.exists():
                for skill_path in scan_dir.iterdir():
                    if skill_path.is_dir():
                        skill_md = skill_path / "SKILL.md"
                        if skill_md.exists():
                            skill_info = self._parse_skill_md(skill_md, skill_path.name)
                            if skill_info:
                                skills.append(skill_info)
                    elif skill_path.suffix == ".md":
                        # Arquivo markdown solto = command
                        skill_info = self._parse_command_md(skill_path)
                        if skill_info:
                            skills.append(skill_info)

        # Skill na raiz (se houver único)
        root_skill = self.plugin_dir / "SKILL.md"
        if root_skill.exists() and not skills:
            skill_info = self._parse_skill_md(root_skill, self.manifest.get("name", "root"))
            if skill_info:
                skills.append(skill_info)

        return skills

    def _parse_skill_md(self, skill_path: Path, skill_name: str) -> dict | None:
        """Parseia um arquivo SKILL.md e retorna informações da skill."""
        try:
            content = skill_path.read_text(encoding="utf-8")

            # Extrair frontmatter YAML (simplificado)
            description = ""
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    frontmatter = parts[1].strip()
                    for line in frontmatter.split("\n"):
                        if line.strip().startswith("description:"):
                            description = line.split(":", 1)[1].strip()
                            break

            return {
                "name": skill_name,
                "description": description,
                "path": str(skill_path.relative_to(self.plugin_dir)),
                "type": "skill",
            }
        except Exception as e:
            logger.error(f"Erro ao parsear skill {skill_path}: {e}")
            return None

    def _parse_command_md(self, cmd_path: Path) -> dict | None:
        """Parseia um arquivo de command (markdown solto)."""
        try:
            content = cmd_path.read_text(encoding="utf-8")
            name = cmd_path.stem

            # Extrair descrição do início do arquivo
            description = ""
            for line in content.split("\n"):
                if line.strip() and not line.startswith("#"):
                    description = line.strip()[:200]
                    break

            return {
                "name": name,
                "description": description,
                "path": str(cmd_path.relative_to(self.plugin_dir)),
                "type": "command",
            }
        except Exception as e:
            logger.error(f"Erro ao parsear command {cmd_path}: {e}")
            return None

    def extract_hooks(self) -> list[dict[str, Any]]:
        """
        Extrai hooks do plugin Claude Code.

        Returns:
            Lista de dicts com informações dos hooks
        """
        if not self.manifest:
            return []

        hooks = []

        # Procurar por hooks/hooks.json
        hooks_file = self.plugin_dir / "hooks" / "hooks.json"
        if hooks_file.exists():
            try:
                with open(hooks_file, "r", encoding="utf-8") as f:
                    hooks_config = json.load(f)

                for event, handlers in hooks_config.get("hooks", {}).items():
                    for handler in handlers:
                        hooks.append(
                            {
                                "event": event,
                                "matcher": handler.get("matcher", ""),
                                "type": handler.get("type", "command"),
                                "command": handler.get("command", ""),
                            }
                        )
            except Exception as e:
                logger.error(f"Erro ao parsear hooks: {e}")

        return hooks

    def extract_mcp_servers(self) -> list[dict[str, Any]]:
        """
        Extrai configurações de MCP servers do plugin.

        Returns:
            Lista de dicts com configurações MCP
        """
        if not self.manifest:
            return []

        mcp_servers = []

        # Procurar por .mcp.json
        mcp_file = self.plugin_dir / ".mcp.json"
        if mcp_file.exists():
            try:
                with open(mcp_file, "r", encoding="utf-8") as f:
                    mcp_config = json.load(f)

                for server_name, server_config in mcp_config.get("mcpServers", {}).items():
                    mcp_servers.append(
                        {
                            "name": server_name,
                            "command": server_config.get("command", ""),
                            "args": server_config.get("args", []),
                            "env": server_config.get("env", {}),
                        }
                    )
            except Exception as e:
                logger.error(f"Erro ao parsear .mcp.json: {e}")

        return mcp_servers

    def extract_tools(self) -> list[dict[str, Any]]:
        """Extrai tools declaradas no manifest.json.

        Procura pela seção "components.tools" no manifest e
        resolve os módulos/functions referenciados.

        Returns:
            Lista de dicts com informações das tools
        """
        if not self.manifest:
            return []

        tools = []

        # Tools declaradas no manifest
        components = self.manifest.get("components", {})
        tool_names = components.get("tools", [])

        for tool_name in tool_names:
            tool_info = self._resolve_tool(tool_name)
            if tool_info:
                tools.append(tool_info)

        return tools

    def _resolve_tool(self, tool_name: str) -> dict | None:
        """Resolve uma tool declarada no manifest.

        Procura por:
        1. tools/<tool_name>.py com decorator @registrar_tool
        2. tools/<tool_name>/__init__.py
        3. tool_config no manifest
        """
        # Tenta encontrar o módulo da tool
        tool_module = self.plugin_dir / "tools" / f"{tool_name}.py"
        tool_package = self.plugin_dir / "tools" / tool_name / "__init__.py"

        if tool_module.exists():
            return {
                "name": tool_name,
                "module": self._to_module_path(tool_module),
                "function": tool_name,
                "description": f"Tool {tool_name} do plugin {self.manifest.get('name', '')}",
                "file": str(tool_module.relative_to(self.plugin_dir)),
            }
        elif tool_package.exists():
            return {
                "name": tool_name,
                "module": self._to_module_path(tool_package),
                "function": tool_name,
                "description": f"Tool {tool_name} do plugin {self.manifest.get('name', '')}",
                "file": str(tool_package.relative_to(self.plugin_dir)),
            }

        # Se não encontrou o arquivo, verifica se tem config explícita
        tool_configs = self.manifest.get("tool_configs", {})
        if tool_name in tool_configs:
            return {
                "name": tool_name,
                **tool_configs[tool_name],
            }

        logger.warning("Tool '%s' declarada mas módulo não encontrado", tool_name)
        return None

    def _to_module_path(self, file_path: Path) -> str:
        """Converte caminho de arquivo para caminho de módulo Python."""
        rel = file_path.relative_to(self.plugin_dir.parent)
        parts = list(rel.parts)
        # Remove .py do último item
        if parts[-1].endswith(".py"):
            parts[-1] = parts[-1][:-3]
        # Remove __init__ do último item
        if parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts)

    def get_plugin_info(self) -> dict[str, Any]:
        """
        Retorna informações completas do plugin para criar o model Plugin.

        Returns:
            Dict com dados do plugin
        """
        if not self.manifest:
            return {}

        return {
            "name": self.manifest.get("name", ""),
            "display_name": self.manifest.get("displayName", self.manifest.get("name", "")),
            "version": self.manifest.get("version", "0.0.1"),
            "description": self.manifest.get("description", ""),
            "author": self.manifest.get("author", {}).get("name", "")
            if isinstance(self.manifest.get("author"), dict)
            else str(self.manifest.get("author", "")),
            "homepage": self.manifest.get("homepage", ""),
            "license": self.manifest.get("license", ""),
            "harness_min_version": self.manifest.get("harness_min_version", ""),
            "manifest_json": self.manifest,
        }

    def install(self) -> tuple[bool, str]:
        """
        Instala o plugin no harness.

        Returns:
            Tupla (sucesso, mensagem)
        """
        from plugin.models import Plugin, PluginComponent, PluginTenantConfig

        # Validar plugin
        if not self.validate_plugin_dir():
            return False, "; ".join(self.errors)

        # Verificar se já existe
        plugin_name = self.manifest.get("name", "")
        if Plugin.objects.filter(name=plugin_name).exists():
            return False, f"Plugin '{plugin_name}' já está instalado"

        # Criar plugin
        plugin_info = self.get_plugin_info()
        # Armazena o diretório do plugin no manifest para referência futura
        plugin_info["manifest_json"]["_plugin_dir"] = str(self.plugin_dir)
        plugin = Plugin.objects.create(**plugin_info)

        # Extrair e criar componentes
        skills = self.extract_skills()
        for skill in skills:
            PluginComponent.objects.create(
                plugin=plugin,
                component_type="skill",
                name=skill["name"],
                description=skill.get("description", ""),
                skill_path=skill.get("path", ""),
                config=skill,
            )

        hooks = self.extract_hooks()
        for hook in hooks:
            PluginComponent.objects.create(
                plugin=plugin,
                component_type="hook",
                name=f"{hook['event']}:{hook.get('matcher', 'all')}",
                description=f"Hook {hook['event']}",
                hook_event=hook["event"],
                config=hook,
            )

        mcp_servers = self.extract_mcp_servers()
        for mcp in mcp_servers:
            PluginComponent.objects.create(
                plugin=plugin,
                component_type="mcp_server",
                name=mcp["name"],
                description=f"MCP Server: {mcp['name']}",
                mcp_config=mcp,
            )

        tools = self.extract_tools()
        for tool in tools:
            PluginComponent.objects.create(
                plugin=plugin,
                component_type="tool",
                name=tool["name"],
                description=tool.get("description", ""),
                tool_config={
                    "module": tool.get("module"),
                    "function": tool.get("function"),
                    "nome": f"plugin_{plugin.name}_{tool['name']}",
                    "descricao": tool.get("description", ""),
                    "schema": tool.get("schema", {}),
                },
            )

        return True, (
            f"Plugin '{plugin_name}' instalado com "
            f"{len(skills)} skills, {len(tools)} tools, "
            f"{len(hooks)} hooks, {len(mcp_servers)} MCP servers"
        )
