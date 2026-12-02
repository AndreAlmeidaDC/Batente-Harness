# TRACE: 008-alta-coesao-baixo-acoplamento | Matriz de controles e evidências do RAG (T026). | sha256:d7b26c77
"""Matriz de controles e evidências do RAG (T026).

Garante que cada controle tem requisito, teste/evidência, responsável e
status — sem declarar certificação não obtida.
"""

from __future__ import annotations

from pathlib import Path

MATRIZ = (
    Path(__file__).resolve().parent.parent.parent
    / "_reversa_forward"
    / "009-epochdb-banco-unico-rag"
    / "matriz_controles_evidencias.md"
)

COLUNAS_OBRIGATORIAS = (
    "ID",
    "Requisito",
    "Controle",
    "Evidência/Teste",
    "Responsável",
    "Status",
    "Base normativa",
)

RFS_OBRIGATORIOS = tuple(f"RF-{i:02d}" for i in range(1, 15))


def _linhas_tabela(texto: str) -> list[list[str]]:
    linhas = []
    for linha in texto.splitlines():
        if linha.strip().startswith("|") and "---" not in linha:
            linhas.append([celula.strip() for celula in linha.strip().strip("|").split("|")])
    return linhas


def test_matriz_existe_e_tem_colunas_obrigatorias():
    assert MATRIZ.exists(), f"matriz ausente: {MATRIZ}"
    linhas = _linhas_tabela(MATRIZ.read_text(encoding="utf-8"))
    assert linhas, "matriz sem tabela"
    cabecalho = linhas[0]
    for coluna in COLUNAS_OBRIGATORIAS:
        assert coluna in cabecalho, f"coluna ausente: {coluna}"


def test_matriz_cobre_todos_os_rfs_com_responsavel_e_status():
    linhas = _linhas_tabela(MATRIZ.read_text(encoding="utf-8"))
    corpo = linhas[1:]
    assert len(corpo) >= len(RFS_OBRIGATORIOS)
    texto_corpo = "\n".join("|".join(celulas) for celulas in corpo)
    for rf in RFS_OBRIGATORIOS:
        assert rf in texto_corpo, f"{rf} sem controle mapeado"
    for linha in corpo:
        responsavel = linha[4]
        status = linha[5]
        assert responsavel and responsavel != "-", f"controle {linha[0]} sem responsável"
        assert status and status != "-", f"controle {linha[0]} sem status"


def test_matriz_nao_alega_certificacao():
    texto = MATRIZ.read_text(encoding="utf-8").lower()
    assert "não equivale a certificação" in texto or "nao equivale a certificacao" in texto
    assert "certificação obtida" not in texto and "certificacao obtida" not in texto
    assert "sistema certificado" not in texto and "somos certificados" not in texto
