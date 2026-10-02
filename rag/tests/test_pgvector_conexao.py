# TRACE: 008-alta-coesao-baixo-acoplamento | T141 conexão/schema pgvector | sha256:a7e3d1c4
"""Testes offline da conexão e do schema do backend pgvector (T141).

Ambiente limpo indexa e busca documento: parâmetros com prioridade
correta (POSTGRES_* > DATABASE_URL > defaults), DSN escapado pelo
pacote psycopg, DDL uma vez por processo com retry e erro claro sem
vazar senha. Sem banco real — execução conjunta na rodada final.
"""

import psycopg
import pytest
from psycopg import conninfo as psycopg_conninfo

import rag.base_vetorial_pgvector as mod
from rag.erros import BackendVetorialFalhou, RagErro

_VARIAVEIS = (
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "POSTGRES_DB",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "DATABASE_URL",
)


@pytest.fixture(autouse=True)
def _estado_limpo(monkeypatch):
    """Zera conexão e flag de schema antes/depois de cada teste."""
    monkeypatch.setattr(mod, "_pg_pool", None)
    monkeypatch.setattr(mod, "_schema_pronto", False)
    yield
    monkeypatch.setattr(mod, "_pg_pool", None)
    monkeypatch.setattr(mod, "_schema_pronto", False)


def _limpar_env(monkeypatch):
    """Remove as variáveis de conexão para tornar o teste hermético."""
    for nome in _VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)


def test_parametros_postgres_env_vence(monkeypatch):
    _limpar_env(monkeypatch)
    monkeypatch.setenv("POSTGRES_HOST", "db-ci")
    monkeypatch.setenv("POSTGRES_PASSWORD", "segredo-ci")
    parametros = mod._parametros_conexao()
    assert parametros["host"] == "db-ci"
    assert parametros["password"] == "segredo-ci"


def test_parametros_database_url_fallback(monkeypatch):
    _limpar_env(monkeypatch)
    monkeypatch.setenv("DATABASE_URL", "postgresql://user1:sen%40ha@pg-alias:5433/outro_banco")
    parametros = mod._parametros_conexao()
    assert parametros == {
        "host": "pg-alias",
        "port": "5433",
        "dbname": "outro_banco",
        "user": "user1",
        "password": "sen@ha",
    }


def test_parametros_defaults_compose(monkeypatch):
    _limpar_env(monkeypatch)
    parametros = mod._parametros_conexao()
    assert parametros == {
        "host": "localhost",
        "port": "5432",
        "dbname": "harness_base_pme",
        "user": "harness",
        "password": "harness",
    }


def test_dsn_escapa_senha_especial():
    parametros = {
        "host": "db",
        "port": "5432",
        "dbname": "harness_base_pme",
        "user": "harness",
        "password": "p@ss:w/rd",
    }
    dsn = psycopg_conninfo.make_conninfo(**parametros)
    reconstruido = psycopg_conninfo.conninfo_to_dict(dsn)
    assert reconstruido["password"] == "p@ss:w/rd"
    assert reconstruido["host"] == "db"


def test_schema_ddl_uma_vez_por_processo(monkeypatch):
    chamadas = {"n": 0}
    monkeypatch.setattr(mod, "_ensure_table", lambda: chamadas.__setitem__("n", chamadas["n"] + 1))
    mod._ensure_initialized()
    mod._ensure_initialized()
    assert chamadas["n"] == 1


def test_schema_retry_apos_falha(monkeypatch):
    chamadas = {"n": 0}

    def _quebra_na_primeira():
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise psycopg.OperationalError("postgres ainda subindo")

    monkeypatch.setattr(mod, "_ensure_table", _quebra_na_primeira)
    with pytest.raises(BackendVetorialFalhou):
        mod._ensure_initialized()
    mod._ensure_initialized()
    assert chamadas["n"] == 2
    assert mod._schema_pronto is True


def test_conexao_falha_vira_erro_claro_sem_senha(monkeypatch):
    _limpar_env(monkeypatch)
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PASSWORD", "senha-super-secreta")

    def _falha(*args, **kwargs):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(mod.psycopg, "connect", _falha)
    with pytest.raises(BackendVetorialFalhou) as excinfo:
        mod._get_pg_connection()
    assert isinstance(excinfo.value, RagErro)
    assert "senha-super-secreta" not in str(excinfo.value)
    assert "connection refused" in str(excinfo.value)
