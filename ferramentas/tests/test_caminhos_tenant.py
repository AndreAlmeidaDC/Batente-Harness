# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T135: filesystem e DuckDB isolados por tenant/department. | sha256:b769ea61
"""Testes da T135: filesystem e DuckDB isolados por tenant/department.

Cobre: raiz por escopo, ancoragem de relativos, bloqueio de traversal e de
absoluto alheio (com auditoria), decorator ``com_caminhos`` (lista, padrão,
bloqueio sem executar), ``file_skill_office`` no helper único, conexões
DuckDB por tenant, identificador de tabela validado e caminho escapado.
Sem banco: ``SecurityEvent`` é best-effort.
"""

import csv
import shutil
from pathlib import Path

import pytest

from ferramentas.caminhos import (
    CaminhoBloqueado,
    com_caminhos,
    raiz_sandbox,
    resolver_caminho,
)

TENANT = "t135"
DEPT_A = "9001"
DEPT_B = "9002"
CTX_A = {"tenant_id": TENANT, "department_id": DEPT_A}
CTX_B = {"tenant_id": TENANT, "department_id": DEPT_B}


@pytest.fixture(autouse=True)
def _sandbox_isolada(tmp_path, settings):
    """Isola a sandbox em diretório temporário gravável pelo usuário de teste.

    Em produção a raiz vem de ``SANDBOX_BASE`` (bind mount ``data/sandbox``,
    dono ``harness``); no host de desenvolvimento o diretório pode pertencer
    ao uid do container e não ser gravável. Apontar para ``tmp_path`` mantém o
    teste fiel ao código sem depender da permissão do bind mount.
    """
    settings.SANDBOX_BASE = tmp_path / "sandbox"
    yield
    shutil.rmtree(tmp_path / "sandbox", ignore_errors=True)


# -- resolver_caminho --------------------------------------------------------


def test_relativo_ancora_na_raiz_do_department():
    alvo = resolver_caminho("rel/a.txt", CTX_A)
    raiz = raiz_sandbox(TENANT, DEPT_A).resolve()
    assert alvo == raiz / "rel" / "a.txt"
    assert alvo.parent.is_dir()


def test_department_muda_a_raiz():
    alvo_a = resolver_caminho("x.txt", CTX_A)
    alvo_b = resolver_caminho("x.txt", CTX_B)
    assert alvo_a != alvo_b
    assert str(alvo_a).endswith(f"/{DEPT_A}/x.txt")
    assert str(alvo_b).endswith(f"/{DEPT_B}/x.txt")


def test_sem_ctx_usa_anon():
    alvo = resolver_caminho("rel/anon.txt", None)
    assert alvo == raiz_sandbox(None) / "rel" / "anon.txt"
    assert str(alvo).endswith("/anon/rel/anon.txt")


def test_traversal_bloqueado_com_auditoria():
    with pytest.raises(CaminhoBloqueado, match="fora da sandbox"):
        resolver_caminho("../fora.txt", CTX_A)
    with pytest.raises(CaminhoBloqueado, match="fora da sandbox"):
        resolver_caminho("rel/../../../etc/passwd", CTX_A)


def test_absoluto_fora_da_raiz_bloqueado():
    with pytest.raises(CaminhoBloqueado, match="fora da sandbox"):
        resolver_caminho("/etc/passwd", CTX_A)


def test_absoluto_dentro_da_raiz_aceito():
    raiz = raiz_sandbox(TENANT, DEPT_A).resolve()
    dentro = str(raiz / "docs" / "ok.pdf")
    alvo = resolver_caminho(dentro, CTX_A)
    assert str(alvo) == dentro


def test_caminho_vazio_bloqueado():
    with pytest.raises(CaminhoBloqueado, match="vazio"):
        resolver_caminho("", CTX_A)
    with pytest.raises(CaminhoBloqueado, match="vazio"):
        resolver_caminho("   ", CTX_A)


def test_symlink_para_fora_bloqueado():
    raiz = raiz_sandbox(TENANT, DEPT_A).resolve()
    raiz.mkdir(parents=True, exist_ok=True)
    link = raiz / "atajo"
    link.symlink_to("/etc/passwd")
    try:
        with pytest.raises(CaminhoBloqueado, match="fora da sandbox"):
            resolver_caminho("atajo", CTX_A)
    finally:
        link.unlink(missing_ok=True)


# -- decorator com_caminhos --------------------------------------------------


def _falsa_tool(entrada: str, saida: str, ctx: dict | None = None) -> dict:
    return {"entrada": entrada, "saida": saida}


def _falsa_lista(arquivos: list[str], saida: str, ctx: dict | None = None) -> dict:
    return {"arquivos": arquivos, "saida": saida}


def _falsa_padrao(caminho: str = "grafico.png", ctx: dict | None = None) -> str:
    return caminho


def test_decorator_resolve_lista_de_caminhos():
    decorada = com_caminhos("arquivos", "saida")(_falsa_lista)
    raiz = raiz_sandbox(TENANT, DEPT_A).resolve()
    resultado = decorada(arquivos=["a.pdf", "sub/b.pdf"], saida="out.pdf", ctx=CTX_A)
    assert resultado["arquivos"] == [str(raiz / "a.pdf"), str(raiz / "sub" / "b.pdf")]
    assert resultado["saida"] == str(raiz / "out.pdf")


def test_decorator_bloqueia_sem_executar():
    chamou = []

    def rastreio(entrada: str, saida: str, ctx: dict | None = None) -> dict:
        chamou.append(True)
        return {"entrada": entrada}

    decorada = com_caminhos("entrada", "saida")(rastreio)
    resultado = decorada(entrada="../fora.csv", saida="out.csv", ctx=CTX_A)
    assert "erro" in resultado
    assert chamou == []


def test_decorator_resolve_padrao_de_caminho():
    decorada = com_caminhos("caminho")(_falsa_padrao)
    caminho = decorada(ctx=CTX_A)
    assert str(caminho).endswith(f"/{TENANT}/{DEPT_A}/grafico.png")


def test_decorator_sem_ctx_ancora_em_anon():
    decorada = com_caminhos("entrada", "saida")(_falsa_tool)
    resultado = decorada(entrada="a.csv", saida="b.csv")
    assert resultado["entrada"] == str(raiz_sandbox(None) / "a.csv")


# -- file_skill_office no helper único --------------------------------------


def test_file_skill_office_escopo_e_traversal():
    from ferramentas.tools_builtin import file_skill_office

    ctx = {"tenant_id": "t135fs", "department_id": DEPT_A}
    ok = file_skill_office("criar", "rel/dados.txt", "oi", ctx)
    assert ok["acao"] == "criar"
    assert (raiz_sandbox("t135fs", DEPT_A) / "rel" / "dados.txt").read_text() == "oi"

    repetido = file_skill_office("criar", "rel/dados.txt", "oi", ctx)
    assert "erro" in repetido

    fora = file_skill_office("criar", "../escape.txt", "x", ctx)
    assert "erro" in fora

    anon = file_skill_office("criar", "rel/anon.txt", "z", None)
    assert anon["acao"] == "criar"


# -- DuckDB por tenant -------------------------------------------------------


@pytest.fixture
def csv_vendas(tmp_path: Path) -> str:
    arquivo = tmp_path / "va'ndas.csv"
    with arquivo.open("w", newline="", encoding="utf-8") as fh:
        escritor = csv.writer(fh)
        escritor.writerow(["mes", "total"])
        escritor.writerow(["jan", 10])
        escritor.writerow(["fev", 20])
    return str(arquivo)


def test_conexao_e_tabela_isoladas_por_tenant(csv_vendas):
    from ferramentas.duckdb_engine import (
        executar_sql,
        listar_tabelas,
        registrar_arquivo,
    )

    registrar_arquivo(caminho=csv_vendas, nome_tabela="vendas_t135a", tenant_id="t135a")
    assert "vendas_t135a" in listar_tabelas("t135a")
    assert listar_tabelas("t135b") == []

    linhas = executar_sql("SELECT count(*) AS n FROM vendas_t135a", tenant_id="t135a")
    assert linhas["linhas"][0]["n"] == 2

    with pytest.raises(Exception, match="does not exist"):
        executar_sql("SELECT * FROM vendas_t135a", tenant_id="t135b")


def test_registrar_rejeita_nome_de_tabela_injetado(csv_vendas):
    from ferramentas.duckdb_engine import registrar_arquivo

    with pytest.raises(ValueError, match="inválido"):
        registrar_arquivo(caminho=csv_vendas, nome_tabela="x; DROP TABLE y", tenant_id="t135a")


def test_registrar_escapa_aspas_no_caminho(csv_vendas):
    from ferramentas.duckdb_engine import executar_sql, registrar_arquivo

    registrar_arquivo(caminho=csv_vendas, nome_tabela="vendas_aspa", tenant_id="t135a")
    linhas = executar_sql("SELECT count(*) AS n FROM vendas_aspa", tenant_id="t135a")
    assert linhas["linhas"][0]["n"] == 2


def test_analise_sql_usa_tenant_do_ctx(csv_vendas):
    from ferramentas.duckdb_engine import registrar_arquivo
    from ferramentas.tools_builtin import analise_sql

    registrar_arquivo(caminho=csv_vendas, nome_tabela="vendas_ctx", tenant_id="t135ctx")
    resultado = analise_sql(
        "SELECT mes FROM vendas_ctx ORDER BY mes",
        ctx={"tenant_id": "t135ctx"},
    )
    assert resultado["linhas"][0]["mes"] == "fev"

    with pytest.raises(Exception, match="does not exist"):
        analise_sql("SELECT * FROM vendas_ctx", ctx={"tenant_id": "t135outro"})


# -- tools nativas com decorator --------------------------------------------


def test_ler_pdf_bloqueia_traversal_pelo_decorator():
    from ferramentas.nativos.tier1.ler_pdf import ler_pdf

    resultado = ler_pdf(caminho="../etc/passwd", ctx=CTX_A)
    assert "erro" in resultado


def test_ler_pdf_caminho_ok_falha_normal_de_leitura():
    from ferramentas.nativos.tier1.ler_pdf import ler_pdf

    resultado = ler_pdf(caminho="inexistente.pdf", ctx=CTX_A)
    assert "erro" in resultado


def test_juntar_pdfs_bloqueia_item_da_lista():
    from ferramentas.nativos.tier3.juntar_pdfs import juntar_pdfs

    resultado = juntar_pdfs(arquivos=["ok.pdf", "../fora.pdf"], saida="out.pdf", ctx=CTX_A)
    assert "erro" in resultado
