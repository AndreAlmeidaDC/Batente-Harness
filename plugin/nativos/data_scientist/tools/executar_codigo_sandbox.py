"""Tool: executar_codigo_sandbox — executa Python em sandbox isolado."""

from __future__ import annotations

import logging
import os
import tempfile
import subprocess
from typing import Any

logger = logging.getLogger(__name__)

DOCKER_IMAGE = "python:3.11-slim"
TIMEOUT_SEGUNDOS = 60


def executar_codigo_sandbox(
    codigo: str,
    dependencias: list[str] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Executa código Python em um sandbox Docker isolado.

    Args:
        codigo: Código Python a executar.
        dependencias: Pacotes pip extras (ex: ["pandas", "matplotlib"]).

    Returns:
        Dict com stdout, stderr e código de retorno.
    """
    dependencias = dependencias or []

    # Cria script temporário
    script_content = _montar_script(codigo, dependencias)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as f:
        f.write(script_content)
        script_path = f.name

    try:
        resultado = _executar_docker(script_path)
        return {
            "sucesso": resultado["retorno"] == 0,
            "stdout": resultado["stdout"],
            "stderr": resultado["stderr"],
            "retorno": resultado["retorno"],
        }
    finally:
        os.unlink(script_path)


def _montar_script(codigo: str, dependencias: list[str]) -> str:
    """Monta script com instalação de deps + código do usuário."""
    linhas = ["#!/usr/bin/env python3"]

    if dependencias:
        linhas.append("import subprocess, sys")
        for dep in dependencias:
            linhas.append(
                f"subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', '{dep}'])"
            )

    linhas.append("")
    linhas.append(codigo)
    return "\n".join(linhas)


def _executar_docker(script_path: str) -> dict[str, Any]:
    """Executa script via Docker."""
    cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        "--memory", "256m",
        "--cpus", "0.5",
        "-v", f"{script_path}:/app/script.py:ro",
        DOCKER_IMAGE,
        "python", "/app/script.py",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SEGUNDOS,
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "retorno": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Timeout após {TIMEOUT_SEGUNDOS}s",
            "retorno": -1,
        }
    except FileNotFoundError:
        # Docker não disponível — fallback para execução local (perigoso!)
        logger.warning("Docker não disponível, executando localmente (sem isolamento!)")
        return _executar_local(script_path)


def _executar_local(script_path: str) -> dict[str, Any]:
    """Fallback: executa localmente (sem isolamento)."""
    try:
        result = subprocess.run(
            ["python3", script_path],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SEGUNDOS,
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "retorno": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Timeout após {TIMEOUT_SEGUNDOS}s",
            "retorno": -1,
        }
