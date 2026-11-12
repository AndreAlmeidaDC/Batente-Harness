# TRACE: 008-alta-coesao-baixo-acoplamento | PluginLoader — carrega tools de qualquer plugin via manifest/DB. | sha256:a04a6787
"""PluginLoader — carrega tools de qualquer plugin via manifest/DB.

Responsabilidade:
- Ler PluginComponent (component_type="tool") do banco
- Importar dinamicamente a função Python indicada em tool_config
- Converter para ToolEspec compatível com ToolBus
- Fornecer SKILL.md content dos plugins para compilar_skills()
"""

from __future__ import annotations

import importlib
import logging
from typing import Any

from pydantic import BaseModel, create_model

logger = logging.getLogger(__name__)


class PluginToolLoader:
    """Carrega tools de plugins ativos para um tenant/department."""

    def get_plugin_tools(
        self,
        tenant_id: str | int | None = None,
        department_id: str | int | None = None,
    ) -> list[dict[str, Any]]:
        """Retorna tools dos plugins ativos para o tenant/department.

        Returns:
            Lista de dicts com: nome, descricao, funcao, esquema, categoria, plugin_name
        """
        from plugin.services.plugin_registry import plugin_registry

        active_plugins = plugin_registry.get_active_plugins(tenant_id, department_id)
        plugin_ids = [p.id for p in active_plugins]

        if not plugin_ids:
            return []

        from plugin.models import PluginComponent

        tool_components = PluginComponent.objects.filter(
            plugin_id__in=plugin_ids,
            component_type="tool",
            is_active=True,
        ).select_related("plugin")

        tools = []
        for comp in tool_components:
            tool_info = self._load_tool_component(comp)
            if tool_info:
                tools.append(tool_info)

        logger.info(
            "Plugin tools carregadas: %d de %d plugins ativos",
            len(tools),
            len(active_plugins),
        )
        return tools

    def get_plugin_skills_content(
        self,
        tenant_id: str | int | None = None,
        department_id: str | int | None = None,
    ) -> list[dict[str, str]]:
        """Retorna conteúdo SKILL.md dos plugins ativos.

        Returns:
            Lista de dicts com: name, skill_markdown, plugin_name
        """
        from plugin.services.plugin_registry import plugin_registry

        active_plugins = plugin_registry.get_active_plugins(tenant_id, department_id)
        plugin_ids = [p.id for p in active_plugins]

        if not plugin_ids:
            return []

        from plugin.models import PluginComponent

        skill_components = PluginComponent.objects.filter(
            plugin_id__in=plugin_ids,
            component_type="skill",
            is_active=True,
        ).select_related("plugin")

        skills = []
        for comp in skill_components:
            content = self._read_skill_content(comp)
            if content:
                skills.append(
                    {
                        "name": f"{comp.plugin.name}:{comp.name}",
                        "skill_markdown": content,
                        "plugin_name": comp.plugin.name,
                    }
                )

        return skills

    def _load_tool_component(self, comp) -> dict[str, Any] | None:
        """Carrega um componente tool do plugin."""
        config = comp.tool_config or comp.config or {}

        module_path = config.get("module")
        function_name = config.get("function")

        if not module_path or not function_name:
            logger.warning(
                "Tool component %s sem module/function em config: %s",
                comp.name,
                config,
            )
            return None

        try:
            func = self._import_function(module_path, function_name)
        except Exception as exc:
            logger.error(
                "Erro ao importar %s.%s do plugin %s: %s",
                module_path,
                function_name,
                comp.plugin.name,
                exc,
            )
            return None

        schema = self._build_schema(config.get("schema", {}))

        return {
            "nome": config.get("nome", f"plugin_{comp.plugin.name}_{comp.name}"),
            "descricao": config.get("descricao", comp.description or comp.name),
            "funcao": func,
            "esquema": schema,
            "categoria": f"plugin:{comp.plugin.name}",
            "requer_aprovacao": config.get("requer_aprovacao", False),
            "plugin_name": comp.plugin.name,
        }

    def _read_skill_content(self, comp) -> str | None:
        """Lê o conteúdo SKILL.md de um componente skill."""
        import os

        if comp.skill_path:
            # Caminho relativo ao diretório do plugin
            from plugin.models import Plugin

            plugin = comp.plugin
            manifest = plugin.manifest_json or {}
            # Tenta encontrar o arquivo baseado no plugin dir
            # Para plugins instalados via ClaudeCodeAdapter, o skill_path
            # é relativo ao plugin_dir original
            return None  # Será lido pelo compilar_skills via file path

        # Se não tem skill_path, tenta ler do config
        config = comp.config or {}
        return config.get("skill_markdown")

    def _import_function(self, module_path: str, function_name: str):
        """Importa uma função de um módulo."""
        module = importlib.import_module(module_path)
        return getattr(module, function_name)

    def _build_schema(self, schema_def: dict) -> type:
        """Constrói um modelo Pydantic a partir de um dict de schema.

        Se schema_def já é um tipo (class), retorna direto.
        Se é dict, cria um modelo dinâmico.
        """
        if isinstance(schema_def, type) and issubclass(schema_def, BaseModel):
            return schema_def

        if not schema_def:
            # Schema vazio — aceita qualquer argumento
            return create_model("PluginToolSchema")

        fields = {}
        for field_name, field_def in schema_def.items():
            if isinstance(field_def, dict):
                f_type = self._resolve_type(field_def.get("type", "str"))
                f_desc = field_def.get("description", "")
                f_default = field_def.get("default")
                if f_default is not None:
                    fields[field_name] = (f_type, f_default)
                else:
                    fields[field_name] = (f_type, ..., f_desc)
            else:
                fields[field_name] = (str, ...)

        return create_model("PluginToolSchema", **fields)

    def _resolve_type(self, type_str: str) -> type:
        """Resolve string de tipo para tipo Python."""
        type_map = {
            "str": str,
            "string": str,
            "int": int,
            "integer": int,
            "float": float,
            "number": float,
            "bool": bool,
            "boolean": bool,
            "list": list,
            "dict": dict,
        }
        return type_map.get(type_str.lower(), str)


plugin_tool_loader = PluginToolLoader()
