# TRACE: 008-alta-coesao-baixo-acoplamento | Coerência de rede, '.env.example' e settings (T178). | sha256:d5e07ec1
"""Coerência de rede, `.env.example` e settings (T178).

Nomes de variável divergentes entre settings, `.env.example` e Compose são
a causa clássica de "a variável não fez efeito". Além disso, os serviços
de dados ficam numa rede sem egress.
"""

import ast
from pathlib import Path

import pytest
import yaml
from django.conf import settings

RAIZ = Path(settings.BASE_DIR)
AJUSTADORES_ENV = {"env", "list", "bool", "int", "db", "db_url", "str", "url", "json", "dict"}
SERVICOS_DADOS = ("postgres", "redis", "epochdb", "phoenix")
SERVICOS_COM_EGRESS = ("app", "celery", "celery-beat")
# Variáveis do próprio container/serviço, não lidas pelo Django.
VARIAVEIS_DO_CONTAINER = {
    "DJANGO_SETTINGS_MODULE",
    "TZ",
    "POSTGRES_INITDB_ARGS",
    "PHOENIX_SQL_DATABASE_URL",
}


def _variaveis_dos_settings() -> set[str]:
    """Nomes passados a ``env()``/ajustadores em qualquer settings."""
    achadas: set[str] = set()
    for arquivo in sorted((RAIZ / "harness_base_pme" / "settings").glob("*.py")):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if not isinstance(no, ast.Call) or not no.args:
                continue
            func = no.func
            nome = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            primeiro = no.args[0]
            if nome in AJUSTADORES_ENV and isinstance(primeiro, ast.Constant):
                if isinstance(primeiro.value, str):
                    achadas.add(primeiro.value)
    return achadas


def _chaves_env_example() -> set[str]:
    """Chaves declaradas no modelo de ambiente."""
    linhas = (RAIZ / ".env.example").read_text(encoding="utf-8").splitlines()
    return {
        linha.split("=")[0].strip()
        for linha in linhas
        if linha.strip() and not linha.startswith("#") and "=" in linha
    }


def _compose() -> dict:
    """Estrutura do Compose de produção."""
    return yaml.safe_load((RAIZ / "docker-compose.yml").read_text(encoding="utf-8"))


def test_toda_variavel_lida_pelos_settings_existe_no_env_example():
    """Nenhuma variável de settings pode ser invisível no `.env.example`."""
    faltando = _variaveis_dos_settings() - _chaves_env_example()

    assert not faltando, f"variáveis sem exemplo: {sorted(faltando)}"


def test_variaveis_de_container_do_compose_sao_conhecidas():
    """Toda variável fixa no Compose existe no exemplo ou é do próprio serviço."""
    compose = _compose()
    churn = set()

    for corpo in compose["services"].values():
        for entrada in corpo.get("environment") or []:
            if isinstance(entrada, str) and "=" in entrada:
                nome = entrada.split("=", 1)[0]
                if not nome.startswith("POSTGRES_"):  # interpolado do .env
                    churn.add(nome)

    desconhecidas = churn - _chaves_env_example() - VARIAVEIS_DO_CONTAINER
    assert not desconhecidas, f"variáveis do Compose sem exemplo: {sorted(desconhecidas)}"


def test_dados_ficam_numa_rede_sem_egress():
    """PostgreSQL, Redis, EpochDB e Phoenix não têm rota para a internet."""
    compose = _compose()

    assert compose["networks"]["backend"]["internal"] is True
    for nome in SERVICOS_DADOS:
        assert compose["services"][nome]["networks"] == ["backend"], nome


def test_app_e_workers_ficam_na_rede_com_egress():
    """Só quem fala com provedores externos tem rede com egress."""
    compose = _compose()

    for nome in SERVICOS_COM_EGRESS:
        assert "frontend" in compose["services"][nome]["networks"], nome
        assert "backend" in compose["services"][nome]["networks"], nome


def test_migrate_so_precisa_do_banco():
    """A janela de migrations não precisa de internet."""
    assert _compose()["services"]["migrate"]["networks"] == ["backend"]


def test_todo_servico_declara_sua_rede():
    """Nenhum serviço fica na rede `default` implícita (escaparia do isolamento)."""
    for nome, corpo in _compose()["services"].items():
        assert corpo.get("networks"), f"{nome} sem rede explícita"


def test_healthcheck_aponta_para_a_rota_de_saude():
    """Docker e Compose consultam o endpoint que existe (T171)."""
    compose = _compose()
    teste_app = compose["services"]["app"]["healthcheck"]["test"]

    assert "/health/" in teste_app[-1]
    assert "/health/" in (RAIZ / "Dockerfile").read_text(encoding="utf-8")


def test_env_example_avisa_que_mock_e_dev():
    """O modelo de ambiente deixa claro que VAULT_MODE=mock é dev (T176)."""
    texto = (RAIZ / ".env.example").read_text(encoding="utf-8")

    linhas = [l for l in texto.splitlines() if l.startswith("VAULT_MODE=")]
    assert linhas == ["VAULT_MODE=mock"]

    comentario = texto[texto.index("# `mock` é exclusivo") : texto.index("VAULT_MODE=mock")]
    assert "desenvolvimento" in comentario
    assert "T176" in comentario


@pytest.mark.parametrize("servico", SERVICOS_DADOS)
def test_servicos_de_dados_dependem_dos_healthchecks(servico):
    """Dependência por saúde evita corrida no start (o app espera o banco)."""
    compose = _compose()
    deps = compose["services"][servico]

    assert (
        "healthcheck" in deps
        or all(
            deps.get("depends_on", {}).get(outro, {}).get("condition") == "service_healthy"
            for outro in deps.get("depends_on", {})
        )
        or servico == "migrate"
    )


# TRACE: 008-alta-coesao-baixo-acoplamento | 15 | sha256:9c75b9a1
def test_env_example_padrao_e_sqlite_nao_postgres():
    """Item 15: copiar `.env.example` sem Docker não aponta para PostgreSQL.

    O `DATABASE_URL` ativo deve ser o SQLite do projeto; o do PostgreSQL só
    pode existir comentado (nota do modo full ao lado).
    """
    texto = (RAIZ / ".env.example").read_text(encoding="utf-8")

    ativos = [
        linha.strip() for linha in texto.splitlines() if linha.strip().startswith("DATABASE_URL=")
    ]
    assert ativos == ["DATABASE_URL=sqlite:///data/harness_dev.sqlite3"]

    comentado = [
        linha.strip()
        for linha in texto.splitlines()
        if linha.strip().startswith("# DATABASE_URL=postgresql://")
    ]
    assert len(comentado) == 1
    assert "modo full" in texto.lower()


# TRACE: 008-alta-coesao-baixo-acoplamento | 14 | sha256:9c75b9a1
def test_setup_dev_usa_sqlite_do_projeto_e_bat_windows_existe():
    """Item 14: sem banco em /tmp e atalho Windows nativo versionado."""
    sh = (RAIZ / "scripts" / "setup_leigo.sh").read_text(encoding="utf-8")
    assert "/tmp/harness_dev" not in sh
    # O .env é derivado do .env.example (que define o sqlite do projeto;
    # coberto por test_env_deve_conter_somente_sqlite_do_projeto_acima).
    assert "cp .env.example .env" in sh
    assert "mkdir -p data" in sh

    bat = (RAIZ / "scripts" / "iniciar.bat").read_bytes()
    bat.decode("ascii")  # sem acentos (o .bat do leigo roda em cmd codepage 850/437)
    assert b"\r\n" in bat  # CRLF
    assert b"manage.py" in bat
    assert b"migrate" in bat
    assert b"runserver 127.0.0.1:8000" in bat
