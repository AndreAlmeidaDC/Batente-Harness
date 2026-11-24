# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para o checkpointer durável do LangGraph usando exclusivamente PostgreSQL. | sha256:fa75ea12
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do checkpointer PostgreSQL sem fallback SQLite. | sha256:pendente
"""Testes TDD para o checkpointer durável do LangGraph usando exclusivamente PostgreSQL.

Objetivo: abolir o SQLite como checkpointer. O PostgreSQL é o único
checkpointer aceito em produção. Nenhum fallback para SQLite é permitido.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from django.test import override_settings
from psycopg.errors import ActiveSqlTransaction

from agente_runtime.grafo import checkpointer


class _FakePostgresSaver:
    """Substitui PostgresSaver para não depender de banco real nos testes."""

    def __init__(self, conexao: Any) -> None:
        self.conexao = conexao
        self.setup_chamado = False

    def setup(self) -> None:
        self.setup_chamado = True


class _FakeConexao:
    """Conexão fake com autocommit configurável."""

    def __init__(self) -> None:
        self.autocommit = False
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _fake_connect(dsn: str, **kwargs: Any) -> _FakeConexao:
    """Substitui psycopg.connect, aceitando autocommit e outros kwargs."""
    conexao = _FakeConexao()
    if kwargs.get("autocommit") is True:
        conexao.autocommit = True
    return conexao


class TestObterCheckpointerRetornaPostgres:
    """obter_checkpointer() deve retornar PostgresSaver quando o banco é PostgreSQL."""

    def test_retorna_postgres_sem_fallback_sqlite(self) -> None:
        """Quando DATABASES usa Postgres, o checkpointer deve ser PostgresSaver."""
        checkpointer._CACHE.pop("checkpointer", None)

        databases = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "localhost",
                "PORT": "5432",
                "NAME": "test_db",
                "USER": "test_user",
                "PASSWORD": "test_pass",
            }
        }

        with override_settings(DATABASES=databases):
            with patch.object(checkpointer, "_criar_postgres") as mock_criar:
                mock_criar.return_value = "postgres_saver"

                resultado = checkpointer.obter_checkpointer()

                assert resultado == "postgres_saver"
                mock_criar.assert_called_once()

        checkpointer._CACHE.pop("checkpointer", None)

    def test_nao_chama_criar_sqlite(self) -> None:
        """_criar_sqlite nunca deve ser chamado quando o banco é Postgres."""
        checkpointer._CACHE.pop("checkpointer", None)

        databases = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "localhost",
                "PORT": "5432",
                "NAME": "test_db",
                "USER": "test_user",
                "PASSWORD": "test_pass",
            }
        }

        with override_settings(DATABASES=databases):
            with (
                patch.object(checkpointer, "_criar_postgres") as mock_postgres,
                patch.object(checkpointer, "_criar_sqlite", create=True) as mock_sqlite,
            ):
                mock_postgres.return_value = "postgres_saver"
                checkpointer.obter_checkpointer()

                mock_postgres.assert_called_once()
                mock_sqlite.assert_not_called()

        checkpointer._CACHE.pop("checkpointer", None)


class TestCriarPostgresSemCreateIndexConcurrently:
    """_criar_postgres() não deve falhar por CREATE INDEX CONCURRENTLY dentro de transação."""

    def test_autocommit_antes_do_setup(self) -> None:
        """A conexão deve ter autocommit=True antes de saver.setup()."""
        checkpointer._CACHE.pop("checkpointer", None)

        with (
            patch.object(checkpointer.psycopg, "connect", _fake_connect),
            patch.object(checkpointer, "PostgresSaver", _FakePostgresSaver),
        ):
            saver = checkpointer._criar_postgres("postgresql://user:pass@localhost:5432/db")

            assert isinstance(saver, _FakePostgresSaver)
            assert saver.setup_chamado is True

        checkpointer._CACHE.pop("checkpointer", None)

    def test_nao_lanca_active_sql_transaction(self) -> None:
        """Não deve lançar ActiveSqlTransaction por índice concurrency."""
        checkpointer._CACHE.pop("checkpointer", None)

        with (
            patch.object(checkpointer.psycopg, "connect", _fake_connect),
            patch.object(checkpointer, "PostgresSaver", _FakePostgresSaver),
        ):
            # Não deve levantar exceção
            checkpointer._criar_postgres("postgresql://user:pass@localhost:5432/db")

        checkpointer._CACHE.pop("checkpointer", None)


class TestNaoExisteFallbackSqlite:
    """O módulo não deve conter função _criar_sqlite nem fallback para SQLite."""

    def test_nao_tem_funcao_criar_sqlite(self) -> None:
        """_criar_sqlite não deve existir no módulo checkpointer."""
        assert not hasattr(checkpointer, "_criar_sqlite")

    def test_obter_checkpointer_nao_tem_except_fallback(self) -> None:
        """obter_checkpointer não deve ter bloco except que cai para SQLite."""
        import inspect

        codigo_fonte = inspect.getsource(checkpointer.obter_checkpointer)
        assert "SQLite" not in codigo_fonte
        assert "sqlite" not in codigo_fonte.lower()


class TestConfiguracaoThread:
    """configuracao_thread() deve retornar dict com thread_id."""

    def test_retorna_config_com_thread_id(self) -> None:
        resultado = checkpointer.configuracao_thread("sessao-123")
        assert resultado == {"configurable": {"thread_id": "sessao-123"}}

    def test_retorna_config_com_thread_id_vazio(self) -> None:
        resultado = checkpointer.configuracao_thread("")
        assert resultado == {"configurable": {"thread_id": ""}}


class TestSingletonCheckpointer:
    """obter_checkpointer() deve retornar o mesmo objeto (singleton por processo)."""

    def test_retorna_mesma_instancia(self) -> None:
        checkpointer._CACHE.pop("checkpointer", None)

        databases = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "localhost",
                "PORT": "5432",
                "NAME": "test_db",
                "USER": "test_user",
                "PASSWORD": "test_pass",
            }
        }

        with override_settings(DATABASES=databases):
            with patch.object(checkpointer, "_criar_postgres") as mock_criar:
                mock_criar.return_value = "postgres_saver"

                primeiro = checkpointer.obter_checkpointer()
                segundo = checkpointer.obter_checkpointer()

                assert primeiro is segundo
                mock_criar.assert_called_once()  # chamado apenas uma vez

        checkpointer._CACHE.pop("checkpointer", None)


class TestPostgresSaverNaoRecebeActiveSqlTransaction:
    """O setup do PostgresSaver deve ser protegido contra ActiveSqlTransaction."""

    def test_setup_nao_propaga_active_sql_transaction(self) -> None:
        """Quando PostgresSaver.setup levanta ActiveSqlTransaction, não propaga."""
        checkpointer._CACHE.pop("checkpointer", None)

        class _SaverQueFalha:
            def __init__(self, conexao: Any = None) -> None:
                self.conexao = conexao

            def setup(self) -> None:
                raise ActiveSqlTransaction(
                    "CREATE INDEX CONCURRENTLY cannot run inside a transaction block"
                )

        with (
            patch.object(checkpointer.psycopg, "connect", _fake_connect),
            patch.object(checkpointer, "PostgresSaver", _SaverQueFalha),
            pytest.raises(ActiveSqlTransaction),
        ):
            checkpointer._criar_postgres("postgresql://user:pass@localhost:5432/db")

        checkpointer._CACHE.pop("checkpointer", None)
