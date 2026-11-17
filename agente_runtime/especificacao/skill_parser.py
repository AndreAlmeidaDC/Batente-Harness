# TRACE: 008-alta-coesao-baixo-acoplamento | Parser de SKILL.md no padrão da Anthropic para AgentSpec. | sha256:aa2ce01a
"""Parser de SKILL.md no padrão da Anthropic para AgentSpec.

Skills são a camada de personalidade do agente: o corpo do markdown vira a
persona (prompt) e o frontmatter YAML declara a parte determinística
(blueprint, ferramentas, gates, verificadores, limites e modelo) que o
runtime impõe em código.
"""

from __future__ import annotations

import hashlib
import io
import logging
import zipfile
from pathlib import Path

import yaml

from agente_runtime.especificacao.spec import (
    AgentSpec,
    GateEspec,
    LimiteEspec,
    ModeloEspec,
    ToolSpec,
    VerificadorEspec,
)

logger = logging.getLogger(__name__)

FRONTMATTER_DELIMITADOR = "---"

# Extensões de arquivo reconhecidas como artefatos de skill
ARQUIVOS_NAO_SKILL_MD = (
    ".py",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".html",
    ".txt",
    ".md",
    ".xml",
    ".ini",
    ".cfg",
)


class SkillInvalida(Exception):
    """SKILL.md sem frontmatter válido ou sem name/description."""


def _dividir_frontmatter(texto: str) -> tuple[dict, str]:
    """Separa o frontmatter YAML do corpo do markdown."""
    linhas = texto.splitlines()
    if not linhas or linhas[0].strip() != FRONTMATTER_DELIMITADOR:
        raise SkillInvalida("SKILL.md deve começar com frontmatter '---'.")
    fim = None
    for i in range(1, len(linhas)):
        if linhas[i].strip() == FRONTMATTER_DELIMITADOR:
            fim = i
            break
    if fim is None:
        raise SkillInvalida("Frontmatter sem delimitar de fechamento.")
    try:
        meta = yaml.safe_load("\n".join(linhas[1:fim])) or {}
    except yaml.YAMLError as exc:
        raise SkillInvalida(f"Frontmatter YAML inválido: {exc}") from exc
    corpo = "\n".join(linhas[fim + 1 :]).strip()
    return meta, corpo


def _ler_meta(valor, chave, padrao=None):
    """Le uma chave da meta retornando o padrão quando ausente."""
    if isinstance(valor, dict) and chave in valor:
        return valor[chave]
    return padrao


def parsear_skill(caminho: Path) -> AgentSpec:
    """Converte um SKILL.md em AgentSpec.

    Requer `name` e `description` no frontmatter (padrão Anthropic). O bloco
    opcional `harness` declara os campos determinísticos.
    """
    texto = caminho.read_text(encoding="utf-8")
    meta, corpo = _dividir_frontmatter(texto)

    nome = meta.get("name")
    descricao = meta.get("description")
    if not nome:
        raise SkillInvalida("Frontmatter sem o campo obrigatório `name`.")
    if not descricao:
        raise SkillInvalida("Frontmatter sem o campo obrigatório `description`.")

    harness = meta.get("harness") or {}

    gates = [
        GateEspec(**g) if isinstance(g, dict) else GateEspec(nome=str(g))
        for g in (_ler_meta(harness, "gates", []) or [])
    ]
    verificadores = [
        VerificadorEspec(**v) if isinstance(v, dict) else VerificadorEspec(tipo=str(v))
        for v in (_ler_meta(harness, "verifiers", []) or [])
    ]
    tools = [ToolSpec(nome=str(t)) for t in (_ler_meta(harness, "tools", []) or [])]
    limites_dados = {
        chave: valor
        for chave, valor in {
            "max_turns": _ler_meta(harness, "max_turns"),
            "budget_limit": _ler_meta(harness, "budget_limit"),
            "max_correcoes": _ler_meta(harness, "max_correcoes"),
            "timeout_llm_s": _ler_meta(harness, "timeout_llm_s"),
        }.items()
        if valor is not None
    }
    modelo_dados = _ler_meta(harness, "model")

    spec = AgentSpec(
        nome=str(nome),
        descricao=str(descricao),
        versao=str(meta.get("version") or "1.0"),
        persona=str(meta.get("persona") or corpo[:4000]),
        skill_markdown=corpo,
        blueprint=str(_ler_meta(harness, "blueprint", "react_loop")),
        tools=tools,
        gates=gates,
        verificadores=verificadores,
        limites=LimiteEspec(**limites_dados) if limites_dados else LimiteEspec(),
        output_schema=meta.get("output_schema"),
        modelo=ModeloEspec(**modelo_dados) if isinstance(modelo_dados, dict) else None,
    )
    logger.info("Skill '%s' parseada: %s", spec.nome, spec.resumo())
    return spec


def carregar_catalogo(raiz: Path) -> dict[str, AgentSpec]:
    """Carrega todos os SKILL.md de um catálogo de skills em um dict por nome."""
    catalogo: dict[str, AgentSpec] = {}
    if not raiz.is_dir():
        return catalogo
    for arquivo in sorted(raiz.glob("*/SKILL.md")):
        try:
            spec = parsear_skill(arquivo)
        except SkillInvalida as exc:
            logger.warning("Skill ignorada (%s): %s", arquivo, exc)
            continue
        catalogo[spec.nome] = spec
    return catalogo


# ── Suporte a .zip e múltiplos artefatos ────────────────────────────────


def _extrair_zip(caminho_zip: Path | io.BytesIO) -> dict[str, bytes]:
    """Extrai todos os arquivos de um .zip em um dict {caminho: bytes}."""
    arquivos: dict[str, bytes] = {}
    with zipfile.ZipFile(caminho_zip) as zf:
        for nome in zf.namelist():
            if nome.endswith("/"):
                continue  # pula pastas
            arquivos[nome] = zf.read(nome)
    return arquivos


def _encontrar_skill_md(arquivos: dict[str, bytes]) -> tuple[str, str] | None:
    """Encontra o SKILL.md (ou .md principal) dentro dos arquivos extraídos."""
    # Prioriza SKILL.md na raiz
    for nome in ("SKILL.md", "skill.md", "Skill.md"):
        if nome in arquivos:
            return nome, arquivos[nome].decode("utf-8")
    # Fallback: primeiro .md encontrado
    for nome, conteudo in arquivos.items():
        if nome.endswith(".md"):
            return nome, conteudo.decode("utf-8")
    return None


def parsear_skill_string(texto: str, nome_arquivo: str = "skill.md") -> AgentSpec:
    """Converte o conteúdo de um SKILL.md (string) em AgentSpec.

    Equivalente a ``parsear_skill`` mas aceita texto direto, útil para
    arquivos extraídos de .zip ou recebidos via upload.
    """
    meta, corpo = _dividir_frontmatter(texto)

    nome = meta.get("name")
    descricao = meta.get("description")
    if not nome:
        raise SkillInvalida(f"Frontmatter sem o campo obrigatório `name` ({nome_arquivo}).")
    if not descricao:
        raise SkillInvalida(f"Frontmatter sem o campo obrigatório `description` ({nome_arquivo}).")

    harness = meta.get("harness") or {}

    gates = [
        GateEspec(**g) if isinstance(g, dict) else GateEspec(nome=str(g))
        for g in (_ler_meta(harness, "gates", []) or [])
    ]
    verificadores = [
        VerificadorEspec(**v) if isinstance(v, dict) else VerificadorEspec(tipo=str(v))
        for v in (_ler_meta(harness, "verifiers", []) or [])
    ]
    tools = [ToolSpec(nome=str(t)) for t in (_ler_meta(harness, "tools", []) or [])]
    limites_dados = {
        chave: valor
        for chave, valor in {
            "max_turns": _ler_meta(harness, "max_turns"),
            "budget_limit": _ler_meta(harness, "budget_limit"),
            "max_correcoes": _ler_meta(harness, "max_correcoes"),
            "timeout_llm_s": _ler_meta(harness, "timeout_llm_s"),
        }.items()
        if valor is not None
    }
    modelo_dados = _ler_meta(harness, "model")

    spec = AgentSpec(
        nome=str(nome),
        descricao=str(descricao),
        versao=str(meta.get("version") or "1.0"),
        persona=str(meta.get("persona") or corpo[:4000]),
        skill_markdown=corpo,
        blueprint=str(_ler_meta(harness, "blueprint", "react_loop")),
        tools=tools,
        gates=gates,
        verificadores=verificadores,
        limites=LimiteEspec(**limites_dados) if limites_dados else LimiteEspec(),
        output_schema=meta.get("output_schema"),
        modelo=ModeloEspec(**modelo_dados) if isinstance(modelo_dados, dict) else None,
    )
    logger.info("Skill '%s' parseada da string (%s): %s", spec.nome, nome_arquivo, spec.resumo())
    return spec


def parsear_skill_zip(
    caminho_zip: Path | io.BytesIO,
) -> tuple[AgentSpec, dict[str, bytes]]:
    """Faz parse de um .zip contendo uma skill completa.

    Extrai o SKILL.md e retorna o AgentSpec junto com todos os demais
    arquivos (código, config, templates, dados, etc.) como bytes.

    Args:
        caminho_zip: Caminho para o .zip ou objeto BytesIO.

    Returns:
        Tupla ``(AgentSpec, {caminho: bytes})`` com o spec da skill e
        todos os artefatos extraídos do .zip.

    Raises:
        SkillInvalida: se não houver SKILL.md válido no .zip.
    """
    arquivos = _extrair_zip(caminho_zip)
    encontrado = _encontrar_skill_md(arquivos)
    if encontrado is None:
        raise SkillInvalida("Arquivo .zip não contém SKILL.md nem nenhum arquivo .md.")

    nome_md, texto_md = encontrado
    spec = parsear_skill_string(texto_md, nome_arquivo=nome_md)

    # Remove o próprio SKILL.md do dicionário de artefatos
    artefatos = {k: v for k, v in arquivos.items() if k != nome_md}

    logger.info(
        "Skill '%s' extraída do .zip: %d artefato(s) além do SKILL.md.",
        spec.nome,
        len(artefatos),
    )
    return spec, artefatos


def calcular_checksum_sha256(caminho_zip: Path | io.BytesIO) -> str:
    """Calcula o checksum SHA-256 de um arquivo .zip."""
    if isinstance(caminho_zip, Path):
        dados = caminho_zip.read_bytes()
    else:
        dados = caminho_zip.getvalue()
    return hashlib.sha256(dados).hexdigest()


def classificar_tipo_arquivo(caminho: str) -> str:
    """Classifica o tipo de arquivo com base na extensão."""
    ext = Path(caminho).suffix.lower()
    mapeamento = {
        ".py": "script",
        ".js": "script",
        ".ts": "script",
        ".json": "config",
        ".yaml": "config",
        ".yml": "config",
        ".toml": "config",
        ".ini": "config",
        ".cfg": "config",
        ".html": "template",
        ".htm": "template",
        ".csv": "data",
        ".tsv": "data",
        ".xml": "data",
        ".txt": "reference",
        ".md": "reference",
        ".zip": "binary",
        ".bin": "binary",
        ".png": "binary",
        ".jpg": "binary",
        ".jpeg": "binary",
        ".pdf": "binary",
    }
    return mapeamento.get(ext, "reference")


__all__ = [
    "SkillInvalida",
    "parsear_skill",
    "parsear_skill_string",
    "parsear_skill_zip",
    "carregar_catalogo",
    "calcular_checksum_sha256",
    "classificar_tipo_arquivo",
]
