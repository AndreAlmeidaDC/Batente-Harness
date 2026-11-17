# TRACE: 008-alta-coesao-baixo-acoplamento | Validador de manifest de plugins. | sha256:5ae718b6
# TRACE: 008-alta-coesao-baixo-acoplamento | Validador de manifest de plugins. | sha256:placeholder
"""Validador de manifest de plugins.

Garante que todo plugin instalado segue o contrato de mercado:
- name: slug válido (a-z0-9_-)
- version: semver (MAJOR.MINOR.PATCH)
- components: lista de componentes com tipo válido
- permissions: permissões exigidas (sandbox:execute, network:egress, fs:write)
- python_deps: dependências Python com versão
"""

from __future__ import annotations

import hashlib
import io
import logging
import zipfile
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator

logger = logging.getLogger(__name__)

PERMISSOES_CONHECIDAS = frozenset(
    {
        "sandbox:execute",
        "network:egress",
        "fs:read",
        "fs:write",
        "mcp:connect",
        "a2a:delegate",
    }
)

TIPOS_COMPONENTE = frozenset({"skill", "tool", "hook", "mcp_server", "agent", "command"})


class ComponenteManifest(BaseModel):
    tipo: str = Field(pattern=r"^[a-z_]+$")
    nome: str = Field(min_length=1, max_length=200)
    descricao: str = ""
    config: dict = Field(default_factory=dict)
    requer_aprovacao: bool = False

    @field_validator("tipo")
    @classmethod
    def _validar_tipo(cls, valor: str) -> str:
        if valor not in TIPOS_COMPONENTE:
            raise ValueError(f"Tipo de componente inválido: {valor}")
        return valor


class PluginManifest(BaseModel):
    """Manifest de plugin (plugin.json ou manifest.json)."""

    name: str = Field(
        min_length=1,
        max_length=200,
        pattern=r"^[a-z0-9_-]+$",
        description="Nome do plugin (slug)",
    )
    version: str = Field(
        pattern=r"^\d+\.\d+\.\d+",
        description="Versão semver (MAJOR.MINOR.PATCH)",
    )
    description: str = ""
    author: str = ""
    license: str = "MIT"
    components: list[ComponenteManifest] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    python_deps: list[str] = Field(default_factory=list)
    harness_min_version: str | None = None

    @field_validator("permissions")
    @classmethod
    def _validar_permissoes(cls, valor: list[str]) -> list[str]:
        invalidas = [p for p in valor if p not in PERMISSOES_CONHECIDAS]
        if invalidas:
            raise ValueError(f"Permissões desconhecidas: {invalidas}")
        return valor


class ManifestInvalido(Exception):
    """Manifest de plugin inválido."""


def validar_manifest(dados: dict) -> PluginManifest:
    """Valida um dicionário de manifest contra o schema de mercado.

    Args:
        dados: Conteúdo do manifest.json como dict.

    Returns:
        PluginManifest validado.

    Raises:
        ManifestInvalido: se o manifest não seguir o contrato.
    """
    try:
        return PluginManifest(**dados)
    except ValidationError as exc:
        erros = "; ".join(str(e) for e in exc.errors())
        raise ManifestInvalido(f"Manifest inválido: {erros}") from exc


def extrair_manifest_de_zip(
    caminho_zip: Path | io.BytesIO,
) -> tuple[dict, dict[str, bytes]]:
    """Extrai o manifest.json e todos os arquivos de um .zip de plugin.

    Args:
        caminho_zip: Caminho para o .zip ou BytesIO.

    Returns:
        Tupla (manifest_dict, {caminho: bytes}) com todos os arquivos.

    Raises:
        ManifestInvalido: se não houver manifest.json válido.
    """
    import json

    arquivos: dict[str, bytes] = {}
    with zipfile.ZipFile(caminho_zip) as zf:
        for nome in zf.namelist():
            if nome.endswith("/"):
                continue
            arquivos[nome] = zf.read(nome)

    # Encontra o manifest
    manifest_bytes = None
    for nome in ("manifest.json", "plugin.json", ".claude-plugin/plugin.json"):
        if nome in arquivos:
            manifest_bytes = arquivos[nome]
            break

    if manifest_bytes is None:
        raise ManifestInvalido("Arquivo .zip não contém manifest.json nem plugin.json.")

    try:
        manifest_dict = json.loads(manifest_bytes.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ManifestInvalido(f"Manifest JSON inválido: {exc}") from exc

    return manifest_dict, arquivos


def calcular_checksum_sha256(caminho_zip: Path | io.BytesIO) -> str:
    """Calcula o checksum SHA-256 de um arquivo .zip."""
    if isinstance(caminho_zip, Path):
        dados = caminho_zip.read_bytes()
    else:
        dados = caminho_zip.getvalue()
    return hashlib.sha256(dados).hexdigest()


def classificar_seguranca(
    permissoes: list[str],
    componentes: list[str],
    tem_rede_egress: bool = False,
) -> str:
    """Classifica o nível de segurança do plugin com base em permissões e componentes.

    Regras de mercado:
    - critico: fs:write ou network:egress sem sandbox, ou componente 'command'
    - alto: sandbox:execute ou mcp:connect
    - medio: fs:read, tool, skill
    - baixo: apenas leitura/configuração
    """
    perms_set = set(permissoes)
    comps_set = set(componentes)

    if "command" in comps_set:
        return "critico"
    if "fs:write" in perms_set or ("network:egress" in perms_set and tem_rede_egress):
        return "critico"
    if "sandbox:execute" in perms_set or "mcp:connect" in perms_set:
        return "alto"
    if "fs:read" in perms_set or {"tool", "skill", "hook"} & comps_set:
        return "medio"
    return "baixo"


__all__ = [
    "PluginManifest",
    "ComponenteManifest",
    "ManifestInvalido",
    "validar_manifest",
    "extrair_manifest_de_zip",
    "calcular_checksum_sha256",
    "classificar_seguranca",
]
