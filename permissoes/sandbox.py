"""Provisionamento de sandbox descartável (zero-trust).

Adaptador Docker para desenvolvimento e interface para E2B/Daytona em
produção, com destruição garantida (via job de limpeza se necessário).
"""

import logging
import subprocess

from django.conf import settings
from django.utils import timezone

from permissoes.models import SandboxInstance

logger = logging.getLogger(__name__)

IMAGEM_BASE = "harness-pme-sandbox:latest"


class SandboxIndisponivel(Exception):
    """Falha ao provisionar a sandbox."""


class Sandbox:
    """Interface de provedor de sandbox."""

    def provisionar(self, session_id):
        """Provisiona a instância e registra no banco."""
        raise NotImplementedError

    def run_command(self, instance_id, command, timeout=30):
        """Executa um comando dentro da sandbox."""
        raise NotImplementedError

    def destruir(self, instance_id):
        """Destrói a sandbox (no-op se já destruída)."""
        raise NotImplementedError


class SandboxDocker(Sandbox):
    """Provedor Docker para desenvolvimento."""

    def provisionar(self, session_id):
        container = subprocess.run(
            ["docker", "run", "-d", "--network", "none", "--name", f"sandbox-{session_id[:8]}", IMAGEM_BASE],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if container.returncode != 0:
            raise SandboxIndisponivel(container.stderr.strip())
        instance_id = container.stdout.strip()
        SandboxInstance.objects.create(
            session_id=session_id, provider="docker", instance_id=instance_id
        )
        logger.info("Sandbox docker provisionada: %s", instance_id)
        return instance_id

    def run_command(self, instance_id, command, timeout=30):
        from permissoes.interceptador import InterceptadorDePermissoes, PermissaoNegada

        try:
            InterceptadorDePermissoes.validar_comando(command)
        except PermissaoNegada:
            raise
        resultado = subprocess.run(
            ["docker", "exec", instance_id, "sh", "-c", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "stdout": resultado.stdout,
            "stderr": resultado.stderr,
            "exit_code": resultado.returncode,
        }

    def destruir(self, instance_id):
        subprocess.run(["docker", "rm", "-f", instance_id], capture_output=True, timeout=60)
        SandboxInstance.objects.filter(instance_id=instance_id).update(
            status="destroyed", destroyed_at=timezone.now()
        )
        logger.info("Sandbox docker destruída: %s", instance_id)


def obter_sandbox():
    """Retorna o provedor de sandbox conforme a configuração."""
    provider = getattr(settings, "SANDBOX_PROVIDER", "docker")
    if provider == "e2b":
        # TODO: implementar adaptador E2B (microVM efêmera) em produção.
        raise SandboxIndisponivel("Provedor E2B ainda não configurado neste ambiente.")
    if provider == "daytona":
        raise SandboxIndisponivel("Provedor Daytona ainda não configurado neste ambiente.")
    return SandboxDocker()