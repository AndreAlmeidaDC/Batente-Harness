# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de leitura da categoria os_arquivo (risco baixo, sem aprovação). | sha256:db7168c3
# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de leitura da categoria os_arquivo. | sha256:pendente
"""Tools de leitura da categoria os_arquivo (risco baixo, sem aprovação)."""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Any

from ferramentas.caminhos import resolver_caminho
from ferramentas.services.rate_limit import verificar_rate_limit


def _verificar_rate_limit_contexto(contexto: dict) -> None:
    """Verifica rate limit para o contexto da sessão."""
    tenant_id = contexto.get("tenant_id")
    session_id = contexto.get("session_id")
    if tenant_id and session_id:
        verificar_rate_limit(tenant_id, session_id)


def listar_diretorio(
    caminho: str = ".",
    *,
    contexto: dict,
    recursivo: bool = False,
    padrao: str | None = None,
    limite: int = 100,
) -> dict[str, Any]:
    """Lista arquivos/pastas dentro de uma raiz autorizada.

    Args:
        caminho: caminho relativo à raiz autorizada (default "." = raiz).
        contexto: ctx da tool (tenant_id, department_id).
        recursivo: se True, lista recursivamente.
        padrao: filtro de nome (glob).
        limite: máximo de itens retornados.

    Returns:
        Dict com ``itens`` (lista de {nome, tipo, caminho}) e ``total``.
    """
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(caminho, contexto)
    if not raiz.is_dir():
        return {"erro": f"Caminho não é um diretório: {caminho}"}

    itens = []
    contador = 0

    def _processar(pasta: Path):
        nonlocal contador
        if contador >= limite:
            return
        try:
            entradas = sorted(pasta.iterdir())
        except PermissionError:
            return
        for entrada in entradas:
            if contador >= limite:
                break
            if padrao and not entrada.match(padrao):
                continue
            rel = entrada.relative_to(raiz)
            itens.append(
                {
                    "nome": entrada.name,
                    "tipo": "diretorio" if entrada.is_dir() else "arquivo",
                    "caminho": str(rel),
                    "tamanho": entrada.stat().st_size if entrada.is_file() else None,
                }
            )
            contador += 1
            if recursivo and entrada.is_dir():
                _processar(entrada)

    _processar(raiz)
    return {"itens": itens, "total": len(itens), "limite": limite}


def info_arquivo(caminho: str, *, contexto: dict) -> dict[str, Any]:
    """Retorna metadados de um arquivo (tamanho, mtime, tipo MIME, hash SHA-256)."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(caminho, contexto)
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    stat = raiz.stat()
    mime_type, _ = mimetypes.guess_type(str(raiz))

    # SHA-256 do conteúdo
    sha256 = hashlib.sha256()
    with raiz.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            sha256.update(bloco)

    return {
        "nome": raiz.name,
        "caminho": str(raiz.relative_to(raiz.parent)),
        "tamanho": stat.st_size,
        "mtime": stat.st_mtime,
        "tipo_mime": mime_type or "application/octet-stream",
        "hash_sha256": sha256.hexdigest(),
    }


def ler_texto(
    caminho: str,
    *,
    contexto: dict,
    encoding: str = "utf-8",
    limite_bytes: int = 100000,
) -> dict[str, Any]:
    """Lê conteúdo de arquivo texto (trunca se exceder limite_bytes)."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(caminho, contexto)
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    tamanho = raiz.stat().st_size
    truncado = False
    with raiz.open("r", encoding=encoding) as f:
        conteudo = f.read(limite_bytes + 1)
        if len(conteudo) > limite_bytes:
            conteudo = conteudo[:limite_bytes]
            truncado = True

    return {
        "nome": raiz.name,
        "caminho": str(raiz),
        "tamanho": tamanho,
        "conteudo": conteudo,
        "truncado": truncado,
        "encoding": encoding,
    }


def calcular_hash(caminho: str, *, contexto: dict, algoritmo: str = "sha256") -> dict[str, Any]:
    """Calcula hash de arquivo (dedup/verificação)."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(caminho, contexto)
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    try:
        hasher = hashlib.new(algoritmo)
    except ValueError:
        return {"erro": f"Algoritmo não suportado: {algoritmo}"}

    with raiz.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            hasher.update(bloco)

    return {
        "nome": raiz.name,
        "caminho": str(raiz),
        "algoritmo": algoritmo,
        "hash": hasher.hexdigest(),
    }


def encontrar_duplicatas(
    caminho_raiz: str = ".",
    *,
    contexto: dict,
    recursivo: bool = True,
) -> dict[str, Any]:
    """Agrupa arquivos por hash; retorna grupos de duplicatas."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(caminho_raiz, contexto)
    if not raiz.is_dir():
        return {"erro": f"Caminho não é um diretório: {caminho_raiz}"}

    hash_para_arquivos: dict[str, list[str]] = {}

    def _varrer(pasta: Path):
        try:
            entradas = sorted(pasta.iterdir())
        except PermissionError:
            return
        for entrada in entradas:
            if entrada.is_dir() and recursivo:
                _varrer(entrada)
            elif entrada.is_file():
                sha256 = hashlib.sha256()
                with entrada.open("rb") as f:
                    for bloco in iter(lambda: f.read(65536), b""):
                        sha256.update(bloco)
                h = sha256.hexdigest()
                hash_para_arquivos.setdefault(h, []).append(str(entrada.relative_to(raiz)))

    _varrer(raiz)

    duplicatas = [
        {"hash": h, "arquivos": arquivos, "quantidade": len(arquivos)}
        for h, arquivos in hash_para_arquivos.items()
        if len(arquivos) > 1
    ]
    duplicatas.sort(key=lambda g: g["quantidade"], reverse=True)

    return {"total_grupos": len(duplicatas), "duplicatas": duplicatas}
