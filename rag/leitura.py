# TRACE: 008-alta-coesao-baixo-acoplamento | Leitura de arquivos multi-formato para markdown. | sha256:41ab5946
"""Leitura de arquivos multi-formato para markdown.

Suporta PDF, DOCX, XLSX/CSV, PPTX e texto puro via `markitdown`.
Áudio e vídeo transcrito são não-objetivos da primeira fatia.
"""

import logging
from pathlib import Path

from markitdown import MarkItDown

logger = logging.getLogger(__name__)


def ler_arquivo(caminho: str) -> str:
    """Converte um arquivo para texto markdown.

    Args:
        caminho: caminho do arquivo a ser lido.

    Returns:
        Conteúdo em markdown.
    """
    arquivo = Path(caminho)
    if not arquivo.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    try:
        md = MarkItDown()
        resultado = md.convert(str(arquivo))
        return resultado.text_content or ""
    except Exception as exc:  # noqa: BLE001 - fallback para texto puro
        logger.warning("Falha na conversao do arquivo (%s), usando leitura bruta: %s", exc, caminho)
        return arquivo.read_text(encoding="utf-8", errors="replace")
