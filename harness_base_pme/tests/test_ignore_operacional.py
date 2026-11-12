# TRACE: 008-alta-coesao-baixo-acoplamento | Estado de execução fora do Git e da imagem (T179). | sha256:3efd79eb
"""Estado de execução fora do Git e da imagem (T179).

`data/` carrega o checkpointer LangGraph (sqlite + WAL/SHM com conteúdo de
sessão), o EpochDB (índice HNSW + Parquet/WAL por tenant), as sandboxes e
o schedule do beat. Nada disso pode ser versionado nem entrar no build
context — o Dockerfile faz `COPY . .`.
"""

import fnmatch
import subprocess
from pathlib import Path

import pytest
from django.conf import settings

RAIZ = Path(settings.BASE_DIR)
CAMINHOS_RUNTIME = (
    "data/langgraph.sqlite3",
    "data/langgraph.sqlite3-wal",
    "data/langgraph.sqlite3-shm",
    "data/epochdb/tenants/abc/memories.parquet",
    "data/sandbox/container",
    "data/celerybeat-schedule",
    "celerybeat-schedule",
    "db.sqlite3",
    "staticfiles/css/base.css",
    ".vault/tenant.key",
    "_tmp_writer.py",
)
ARQUIVOS_DE_CODIGO = (
    "harness_base_pme/settings/base.py",
    "interface_no_code/views/chat.py",
    "agente_runtime/grafo/react_loop_helpers.py",
)


def _regras(arquivo: str) -> list[str]:
    """Padrões de ignore de um arquivo, sem comentários."""
    linhas = (RAIZ / arquivo).read_text(encoding="utf-8").splitlines()
    return [l.strip() for l in linhas if l.strip() and not l.strip().startswith("#")]


def _ignorado(regras: list[str], caminho: str) -> bool:
    """Aplica as regras com a mesma semântica de diretório do Git/Docker."""
    for regra in regras:
        if regra.endswith("/"):
            if caminho == regra[:-1] or caminho.startswith(regra):
                return True
        elif fnmatch.fnmatch(caminho, regra):
            return True
    return False


@pytest.mark.parametrize("caminho", CAMINHOS_RUNTIME)
def test_gitignore_cobre_estado_runtime(caminho):
    """Nenhum artefato de execução é versionável."""
    assert _ignorado(_regras(".gitignore"), caminho), caminho


@pytest.mark.parametrize("caminho", CAMINHOS_RUNTIME)
def test_dockerignore_cobre_estado_runtime(caminho):
    """Nenhum artefato de execução entra no build context (`COPY . .`)."""
    assert _ignorado(_regras(".dockerignore"), caminho), caminho


@pytest.mark.parametrize("arquivo", ARQUIVOS_DE_CODIGO)
@pytest.mark.parametrize("ignore", [".gitignore", ".dockerignore"])
def test_ignore_nao_engole_codigo(arquivo, ignore):
    """As regras novas não podem excluir código-fonte."""
    assert not _ignorado(_regras(ignore), arquivo), f"{ignore} engole {arquivo}"


def _rastreados() -> list[str]:
    """Arquivos versionados, ou lista vazia se o Git não estiver disponível."""
    try:
        resultado = subprocess.run(
            ["git", "ls-files"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):  # sem git no ambiente
        return []
    return resultado.stdout.splitlines()


def test_nenhum_arquivo_de_runtime_esta_versionado():
    """`git ls-files` não devolve nada de data/, *.sqlite3 ou .vault/."""
    rastreados = _rastreados()
    if not rastreados:
        pytest.skip("git indisponível neste ambiente")

    fontes = [
        p
        for p in rastreados
        if p.startswith(("data/", ".vault/", "staticfiles/"))
        or p.endswith((".sqlite3", ".sqlite3-wal", ".sqlite3-shm", ".db"))
        or Path(p).name.startswith("celerybeat-schedule")
    ]

    assert not fontes, f"estado runtime versionado: {fontes}"


def test_env_e_segredos_continuam_ignorados():
    """`.env` real e chaves do vault nunca são versionadas."""
    regras = _regras(".gitignore")

    assert _ignorado(regras, ".env")
    assert _ignorado(regras, ".vault/qualquer.key")
