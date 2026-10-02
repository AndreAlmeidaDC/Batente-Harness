"""Serviços do app plugin."""

from plugin.services.claude_adapter import ClaudeCodeAdapter
from plugin.services.plugin_registry import PluginRegistry, plugin_registry

__all__ = ["ClaudeCodeAdapter", "PluginRegistry", "plugin_registry"]
