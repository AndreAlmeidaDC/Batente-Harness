# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de ingestão: leitura de arquivos e fatiamento em chunks. | sha256:75c6ced9
"""Testes de ingestão: leitura de arquivos e fatiamento em chunks."""

from pathlib import Path

import pytest

from rag.chunks import fatiar_texto
from rag.leitura import ler_arquivo


def test_fatiar_texto_respeita_tamanho_e_overlap():
    """Chunks devem respeitar tamanho máximo e overlap configurados."""
    texto = "a" * 1000
    chunks = fatiar_texto(texto, tamanho=200, overlap=50)

    assert len(chunks) > 1
    assert all(len(c.texto) <= 200 for c in chunks)
    assert chunks[0].indice == 0
    assert chunks[1].indice == 1
    # Overlap: o segundo chunk começa 150 caracteres após o início
    assert chunks[1].texto[0:50] == texto[150:200]


def test_fatiar_texto_texto_vazio():
    """Texto vazio ou em branco deve retornar lista vazia."""
    assert fatiar_texto("") == []
    assert fatiar_texto("   ") == []


def test_fatiar_texto_overlap_invalido():
    """Overlap >= tamanho e corrigido automaticamente (nao levanta erro)."""
    chunks = fatiar_texto("texto", tamanho=10, overlap=10)
    assert len(chunks) >= 1


def test_ler_arquivo_txt(tmp_path):
    """Leitura de arquivo de texto puro retorna o conteúdo."""
    arquivo = Path(tmp_path) / "nota.txt"
    arquivo.write_text("Nota interna sobre políticas.", encoding="utf-8")

    conteudo = ler_arquivo(str(arquivo))

    assert "políticas" in conteudo.lower()


def test_ler_arquivo_inexistente():
    """Arquivo inexistente deve levantar FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        ler_arquivo("caminho/que/nao/existe.txt")
