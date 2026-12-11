# TRACE: 008-alta-coesao-baixo-acoplamento | Teste anti-regressão: garante que o PL 2338/2023 não seja afirmado como "Lei 15.160/2025". | sha256:c1444abc
# TRACE: 018 | Teste anti-regressão: PL 2338 não é Lei 15.160/2025. | sha256:pendente
"""Teste anti-regressão: garante que o PL 2338/2023 não seja afirmado como "Lei 15.160/2025".

O PL 2338/2023 é um projeto de lei em tramitação, não é lei. A Lei 15.160/2025
trata do Código Penal (atenuante etária e prescrição em crimes sexuais contra
a mulher) — não tem relação com IA.

Este teste falha se qualquer arquivo de texto do repo afirmar o contrário.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

# Padrões que NÃO devem aparecer em nenhum arquivo do repo.
PATTERNS_PROIBIDOS = [
    re.compile(r"Lei\s*15\.160", re.IGNORECASE),
    re.compile(r"PL\s+2338.*Lei", re.IGNORECASE),
]

# Extensões de arquivo a serem verificadas.
EXTENSOES_VERIFICAR = {".py", ".md", ".env", ".example", ".html", ".txt"}

# Diretórios raiz a varrer (evita .venv, node_modules, .git, etc.).
DIRS_RAIZ = {
    Path("agente_runtime"),
    Path("permissoes"),
    Path("interface_no_code"),
    Path("docs"),
    Path("tests"),
    Path("billing_byok"),
    Path("harness_base_pme"),
    Path("observabilidade"),
    Path("multi_tenant"),
    Path("skills"),
    Path("contexto"),
    Path("memoria"),
    Path("rag"),
    Path("auditoria"),
    Path("plugin"),
    Path("mcp_hub"),
    Path("a2a_hub"),
    Path("verificacao"),
    Path("super_admin"),
}


def _arquivos_do_repo() -> list[Path]:
    """Lista arquivos de texto relevantes do repositório."""
    arquivos: list[Path] = []
    for raiz in DIRS_RAIZ:
        if not raiz.exists():
            continue
        for caminho in raiz.rglob("*"):
            if not caminho.is_file():
                continue
            if caminho.suffix in EXTENSOES_VERIFICAR or caminho.name == ".env.example":
                arquivos.append(caminho)
    return sorted(arquivos)


@pytest.mark.django_db(False)
@pytest.mark.parametrize("caminho", _arquivos_do_repo(), ids=lambda p: str(p))
def test_nao_afirma_pl_2338_como_lei(caminho: Path):
    """Falha se qualquer arquivo afirmar que PL 2338 é Lei 15.160/2025."""
    try:
        conteudo = caminho.read_text(encoding="utf-8")
    except (UnicodeDecodeError, PermissionError, OSError):
        pytest.skip(f"Não foi possível ler {caminho}")

    for padrao in PATTERNS_PROIBIDOS:
        if padrao.search(conteudo):
            pytest.fail(
                f"{caminho} afirma padrão proibido: {padrao.pattern}. "
                "PL 2338/2023 é projeto de lei em tramitação, não Lei 15.160/2025."
            )
