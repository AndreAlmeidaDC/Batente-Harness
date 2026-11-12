# TRACE: 008-alta-coesao-baixo-acoplamento | Servico de registro e gerenciamento de plugins. | sha256:f570087e
"""Servico de registro e gerenciamento de plugins."""

import hashlib
import io
import logging
import zipfile
from pathlib import Path
from typing import Any

from django.utils import timezone

logger = logging.getLogger(__name__)


class PluginRegistry:
    """
    Registry central para gerenciar plugins no harness.

    Fornece metodos para:
    - Instalar/desinstalar plugins
    - Ativar/desativar plugins por tenant
    - Listar plugins disponiveis
    - Obter skills de plugins ativos
    """

    def __init__(self):
        self._cache = {}

    def install_plugin(self, plugin_dir: str, source: str = "claude_code") -> tuple[bool, str]:
        from plugin.models import PluginAuditLog
        from plugin.services.claude_adapter import ClaudeCodeAdapter
        from plugin.services.manifest_validator import validar_manifest, ManifestInvalido

        if source == "claude_code":
            adapter = ClaudeCodeAdapter(plugin_dir)
            success, message = adapter.install()

            if success:
                plugin_name = adapter.manifest.get("name", "unknown")
                # Valida o manifest após a instalação
                try:
                    validar_manifest(adapter.manifest)
                except ManifestInvalido as exc:
                    logger.warning(
                        "Plugin instalado com manifest inválido: %s | %s",
                        plugin_name,
                        exc,
                    )
                    message += f" | Aviso: {exc}"

                self._log_audit(
                    action="PLUGIN_INSTALLED",
                    details={"plugin": plugin_name, "source": source, "dir": plugin_dir},
                )

            return success, message
        else:
            return False, f"Fonte '{source}' nao suportada ainda"

    def install_from_zip(
        self,
        arquivo_zip_path,
        tenant_id=None,
        department_id=None,
    ) -> tuple[bool, str]:
        """Instala um plugin a partir de um arquivo .zip.

        O .zip deve conter obrigatoriamente um manifest.json e pode conter
        código Python, skills, templates, etc.

        Args:
            arquivo_zip_path: Caminho para o .zip ou objeto file-like.
            tenant_id: ID do tenant (opcional).
            department_id: ID do departamento (opcional).

        Returns:
            Tupla (sucesso, mensagem).
        """
        from io import BytesIO

        from plugin.models import Plugin, PluginAuditLog
        from plugin.services.claude_adapter import ClaudeCodeAdapter
        from plugin.services.manifest_validator import (
            classificar_seguranca,
            extrair_manifest_de_zip,
            validar_manifest,
            ManifestInvalido,
        )

        try:
            if isinstance(arquivo_zip_path, (str, Path)):
                with open(arquivo_zip_path, "rb") as f:
                    dados_zip = f.read()
                origem = Path(arquivo_zip_path)
            else:
                dados_zip = arquivo_zip_path.read()
                origem = None

            checksum = self._checksum_sha256(dados_zip)
            manifest_dict, arquivos = extrair_manifest_de_zip(BytesIO(dados_zip))
            manifest = validar_manifest(manifest_dict)

        except ManifestInvalido as exc:
            return False, f"Manifest inválido: {exc}"
        except zipfile.BadZipFile:
            return False, "Arquivo .zip corrompido ou inválido."
        except Exception as exc:  # noqa: BLE001
            logger.exception("Erro ao processar .zip do plugin")
            return False, f"Erro ao processar .zip: {exc}"

        # Verifica se já existe plugin com este nome
        try:
            plugin = Plugin.objects.get(name=manifest.name)
            # Atualiza plugin existente
            plugin.version = manifest.version
            plugin.description = manifest.description
            plugin.author = manifest.author
            plugin.license = manifest.license
            plugin.manifest_json = manifest.model_dump()
            plugin.checksum_sha256 = checksum
            plugin.dependencias_python = manifest.python_deps
            plugin.permissoes_exigidas = manifest.permissions
            plugin.classificacao_seguranca = classificar_seguranca(
                manifest.permissions,
                [c.tipo for c in manifest.components],
                tem_rede_egress="network:egress" in manifest.permissions,
            )
            plugin.harness_min_version = manifest.harness_min_version or ""
            plugin.status = "INSTALLED"
            plugin.save()

            self._log_audit(
                action="PLUGIN_UPDATED",
                details={
                    "plugin": manifest.name,
                    "version": manifest.version,
                    "checksum": checksum,
                },
            )
            return True, f"Plugin '{manifest.name}' atualizado para v{manifest.version}."

        except Plugin.DoesNotExist:
            pass

        # Cria novo plugin
        plugin = Plugin.objects.create(
            name=manifest.name,
            display_name=manifest.name,
            version=manifest.version,
            description=manifest.description,
            author=manifest.author,
            license=manifest.license,
            manifest_json=manifest.model_dump(),
            checksum_sha256=checksum,
            dependencias_python=manifest.python_deps,
            permissoes_exigidas=manifest.permissions,
            classificacao_seguranca=classificar_seguranca(
                manifest.permissions,
                [c.tipo for c in manifest.components],
                tem_rede_egress="network:egress" in manifest.permissions,
            ),
            harness_min_version=manifest.harness_min_version or "",
            status="INSTALLED",
        )

        # Cria componentes a partir do manifest
        from plugin.models import PluginComponent

        for comp in manifest.components:
            PluginComponent.objects.create(
                plugin=plugin,
                component_type=comp.tipo,
                name=comp.nome,
                description=comp.descricao,
                config=comp.config,
                is_active=True,
            )

        self._log_audit(
            action="PLUGIN_INSTALLED",
            details={
                "plugin": manifest.name,
                "version": manifest.version,
                "checksum": checksum,
                "componentes": len(manifest.components),
            },
        )

        return True, f"Plugin '{manifest.name}' v{manifest.version} instalado com sucesso."

    def install_from_marketplace(
        self, plugin_spec: str, source: str = "claude_code"
    ) -> tuple[bool, str]:
        import os
        import tempfile
        import subprocess

        if "@" not in plugin_spec:
            return False, f"Formato invalido: '{plugin_spec}'. Use: name@source"

        plugin_name, plugin_source = plugin_spec.rsplit("@", 1)

        source_map = {
            "claude-plugins-official": "https://github.com/anthropics/claude-plugins-official",
            "community": "https://github.com/claude-plugins-community",
        }

        repo_url = source_map.get(plugin_source, f"https://github.com/{plugin_source}")

        temp_dir = tempfile.mkdtemp(prefix="plugin_")
        plugin_dir = os.path.join(temp_dir, plugin_name)

        try:
            logger.info(f"Clonando plugin '{plugin_name}' de {repo_url}...")

            work_dir = os.path.join(temp_dir, "repo")
            os.makedirs(work_dir)

            result = subprocess.run(["git", "init"], cwd=work_dir, capture_output=True, text=True)
            if result.returncode != 0:
                return False, f"Erro ao inicializar repositorio: {result.stderr}"

            result = subprocess.run(
                ["git", "remote", "add", "origin", repo_url],
                cwd=work_dir,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                return False, f"Erro ao adicionar remote: {result.stderr}"

            result = subprocess.run(
                ["git", "config", "core.sparseCheckout", "true"],
                cwd=work_dir,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                return False, f"Erro ao configurar sparse checkout: {result.stderr}"

            sparse_file = os.path.join(work_dir, ".git", "info", "sparse-checkout")
            with open(sparse_file, "w") as f:
                f.write(f"plugins/{plugin_name}/\n")
                f.write(f"plugins/{plugin_name}/**\n")

            result = subprocess.run(
                ["git", "pull", "--depth", "1", "origin", "main"],
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode != 0:
                result = subprocess.run(
                    ["git", "pull", "--depth", "1", "origin", "master"],
                    cwd=work_dir,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                if result.returncode != 0:
                    return False, f"Erro ao baixar plugin: {result.stderr}"

            plugin_path = Path(work_dir) / "plugins" / plugin_name
            if not plugin_path.exists():
                plugins_dir = Path(work_dir) / "plugins"
                if plugins_dir.exists():
                    contents = [d.name for d in plugins_dir.iterdir() if d.is_dir()]
                    return False, f"Plugin '{plugin_name}' nao encontrado. Disponiveis: {contents}"
                else:
                    return False, f"Diretorio 'plugins' nao encontrado no repositorio"

            import shutil

            if os.path.exists(plugin_dir):
                shutil.rmtree(plugin_dir)
            shutil.copytree(str(plugin_path), plugin_dir)

            plugin_path_final = Path(plugin_dir)
            manifest_found = False
            for candidate in [
                plugin_path_final / "manifest.json",
                plugin_path_final / ".claude-plugin" / "plugin.json",
            ]:
                if candidate.exists():
                    manifest_found = True
                    break

            if not manifest_found:
                contents = list(plugin_path_final.iterdir())
                return (
                    False,
                    f"Plugin '{plugin_name}' invalido: manifest nao encontrado. Conteudo: {[c.name for c in contents]}",
                )

            from plugin.services.claude_adapter import ClaudeCodeAdapter

            adapter = ClaudeCodeAdapter(plugin_dir)
            success, message = adapter.install()

            if success:
                self._log_audit(
                    action="PLUGIN_INSTALLED",
                    details={
                        "plugin": plugin_name,
                        "source": "marketplace",
                        "repo": repo_url,
                        "spec": plugin_spec,
                    },
                )

            return success, message

        except subprocess.TimeoutExpired:
            return False, "Timeout ao clonar repositorio"
        except Exception as e:
            logger.error(f"Erro ao instalar plugin do marketplace: {e}")
            return False, f"Erro ao instalar plugin: {str(e)}"
        finally:
            import shutil

            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def uninstall_plugin(self, plugin_name: str) -> tuple[bool, str]:
        from plugin.models import Plugin, PluginAuditLog

        try:
            plugin = Plugin.objects.get(name=plugin_name)
            plugin_name_display = plugin.name

            plugin.components.all().delete()
            plugin.tenant_configs.all().delete()
            plugin.delete()

            self._log_audit(action="PLUGIN_UNINSTALLED", details={"plugin": plugin_name_display})

            return True, f"Plugin '{plugin_name_display}' desinstalado"
        except Plugin.DoesNotExist:
            return False, f"Plugin '{plugin_name}' nao encontrado"

    def activate_plugin(self, plugin_name: str, tenant_id, department_id=None) -> tuple[bool, str]:
        from multi_tenant.models import Tenant, Department
        from plugin.models import Plugin, PluginTenantConfig, PluginAuditLog

        try:
            plugin = Plugin.objects.get(name=plugin_name)

            if isinstance(tenant_id, str):
                tenant_id = tenant_id.strip()
            tenant = Tenant.objects.get(id=tenant_id)

            department = None
            if department_id:
                if isinstance(department_id, str):
                    department_id = department_id.strip()
                department = Department.objects.get(id=department_id)

            config, created = PluginTenantConfig.objects.update_or_create(
                plugin=plugin,
                tenant=tenant,
                department=department,
                defaults={"is_active": True, "activated_at": timezone.now()},
            )

            if plugin.status != "ACTIVE":
                plugin.activate()

            self._log_audit(
                action="PLUGIN_ACTIVATED",
                details={
                    "plugin": plugin_name,
                    "tenant_id": str(tenant_id),
                    "department_id": str(department_id) if department_id else None,
                },
            )

            action = "ativado" if created else "atualizado"
            return True, f"Plugin '{plugin_name}' {action} para tenant '{tenant.name}'"

        except Plugin.DoesNotExist:
            return False, f"Plugin '{plugin_name}' nao encontrado"
        except Tenant.DoesNotExist:
            return False, f"Tenant '{tenant_id}' nao encontrado"
        except Department.DoesNotExist:
            return False, f"Department '{department_id}' nao encontrado"
        except Exception as e:
            logger.error(f"Erro ao ativar plugin: {e}")
            return False, f"Erro ao ativar plugin: {str(e)}"

    def deactivate_plugin(
        self, plugin_name: str, tenant_id, department_id=None
    ) -> tuple[bool, str]:
        from multi_tenant.models import Tenant, Department
        from plugin.models import Plugin, PluginTenantConfig, PluginAuditLog

        try:
            plugin = Plugin.objects.get(name=plugin_name)

            if isinstance(tenant_id, str):
                tenant_id = tenant_id.strip()
            tenant = Tenant.objects.get(id=tenant_id)

            department = None
            if department_id:
                if isinstance(department_id, str):
                    department_id = department_id.strip()
                department = Department.objects.get(id=department_id)

            updated = PluginTenantConfig.objects.filter(
                plugin=plugin, tenant=tenant, department=department
            ).update(is_active=False)

            if updated:
                self._log_audit(
                    action="PLUGIN_DEACTIVATED",
                    details={
                        "plugin": plugin_name,
                        "tenant_id": str(tenant_id),
                        "department_id": str(department_id) if department_id else None,
                    },
                )
                return True, f"Plugin '{plugin_name}' desativado para tenant '{tenant.name}'"
            else:
                return False, f"Plugin '{plugin_name}' nao esta ativo para este tenant"

        except Plugin.DoesNotExist:
            return False, f"Plugin '{plugin_name}' nao encontrado"
        except Tenant.DoesNotExist:
            return False, f"Tenant '{tenant_id}' nao encontrado"
        except Department.DoesNotExist:
            return False, f"Department '{department_id}' nao encontrado"
        except Exception as e:
            logger.error(f"Erro ao desativar plugin: {e}")
            return False, f"Erro ao desativar plugin: {str(e)}"

    def get_active_plugins(self, tenant_id, department_id=None) -> list:
        from django.db import models
        from plugin.models import PluginTenantConfig

        if isinstance(tenant_id, str):
            tenant_id = tenant_id.strip()

        configs = PluginTenantConfig.objects.filter(tenant_id=tenant_id, is_active=True)

        if department_id:
            if isinstance(department_id, str):
                department_id = department_id.strip()
            configs = configs.filter(
                models.Q(department_id=department_id) | models.Q(department__isnull=True)
            )
        else:
            configs = configs.filter(department__isnull=True)

        return [config.plugin for config in configs.select_related("plugin")]

    def get_plugin_skills(self, tenant_id, department_id=None) -> list[dict]:
        from plugin.models import PluginComponent

        active_plugins = self.get_active_plugins(tenant_id, department_id)
        plugin_ids = [p.id for p in active_plugins]

        skills = PluginComponent.objects.filter(
            plugin_id__in=plugin_ids, component_type="skill", is_active=True
        ).select_related("plugin")

        return [
            {
                "plugin": skill.plugin.name,
                "name": f"{skill.plugin.name}:{skill.name}",
                "description": skill.description,
                "path": skill.skill_path,
            }
            for skill in skills
        ]

    def _log_audit(self, action: str, details: dict[str, Any] = None):
        from plugin.models import PluginAuditLog

        try:
            PluginAuditLog.objects.create(action=action, details=details or {})
        except Exception as e:
            logger.error(f"Erro ao registrar auditoria: {e}")

    @staticmethod
    def _checksum_sha256(dados: bytes) -> str:
        """Calcula o checksum SHA-256 de bytes."""
        return hashlib.sha256(dados).hexdigest()


plugin_registry = PluginRegistry()
