# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de organização da categoria os_arquivo (risco alto, requer aprovação). | sha256:d5f8b821
# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de organização da categoria os_arquivo (requer aprovação). | sha256:pendente
"""Tools de organização da categoria os_arquivo (risco alto, requer aprovação)."""

from __future__ import annotations

from typing import Any

from ferramentas.caminhos import resolver_caminho


def organizar_por_extensao(
    caminho_raiz: str,
    *,
    contexto: dict,
    destino: str | None = None,
) -> dict[str, Any]:
    """Move arquivos para subpastas por extensão (ex: .pdf → documentos/pdf/)."""
    raiz = resolver_caminho(
        caminho_raiz, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )
    if not raiz.is_dir():
        return {"erro": f"Caminho não é um diretório: {caminho_raiz}"}

    alvo_base = (
        resolver_caminho(destino, contexto, operacao_requer_escrita=True) if destino else raiz
    )

    movidos = []
    erros = []

    for entrada in raiz.iterdir():
        if not entrada.is_file():
            continue
        extensao = entrada.suffix.lower().lstrip(".") or "sem_extensao"
        pasta_destino = alvo_base / extensao
        pasta_destino.mkdir(parents=True, exist_ok=True)
        destino_arquivo = pasta_destino / entrada.name

        try:
            shutil_move = __import__("shutil").move
            shutil_move(str(entrada), str(destino_arquivo))
            movidos.append({"origem": str(entrada), "destino": str(destino_arquivo)})
        except Exception as exc:  # noqa: BLE001
            erros.append({"arquivo": str(entrada), "erro": str(exc)})

    return {
        "status": "organizado",
        "raiz": str(raiz),
        "movidos": movidos,
        "erros": erros,
        "total_movidos": len(movidos),
    }


def limpar_temporarios(
    caminho_raiz: str,
    *,
    contexto: dict,
    padrao: str = "*.tmp",
    dias_minimos: int = 7,
) -> dict[str, Any]:
    """Move temporários antigos para quarentena."""
    import time

    raiz = resolver_caminho(
        caminho_raiz, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )
    if not raiz.is_dir():
        return {"erro": f"Caminho não é um diretório: {caminho_raiz}"}

    agora = time.time()
    limite_idade = dias_minimos * 86400  # segundos

    movidos_para_quarentena = []
    erros = []

    for entrada in raiz.rglob(padrao):
        if not entrada.is_file():
            continue
        idade = agora - entrada.stat().st_mtime
        if idade < limite_idade:
            continue
        try:
            from ferramentas.services.tools_exclusao import _mover_para_quarentena

            destino = _mover_para_quarentena(entrada, contexto, contexto["tenant_id"])
            movidos_para_quarentena.append({"origem": str(entrada), "quarentena": str(destino)})
        except Exception as exc:  # noqa: BLE001
            erros.append({"arquivo": str(entrada), "erro": str(exc)})

    return {
        "status": "limpeza_concluida",
        "raiz": str(raiz),
        "padrao": padrao,
        "dias_minimos": dias_minimos,
        "movidos_para_quarentena": movidos_para_quarentena,
        "total_movidos": len(movidos_para_quarentena),
        "erros": erros,
    }
