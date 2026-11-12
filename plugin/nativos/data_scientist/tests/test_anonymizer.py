# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/anonymizer.py — anonimização LGPD. | sha256:a47e5053
"""Testes para tratamento/anonymizer.py — anonimização LGPD."""

import duckdb
import pytest

from plugin.nativos.data_scientist.tratamento.anonymizer import DataAnonymizer


@pytest.fixture
def conexao():
    conn = duckdb.connect()
    yield conn
    conn.close()


@pytest.fixture
def anonymizer():
    return DataAnonymizer()


@pytest.fixture
def tabela_com_pii(conexao):
    conexao.execute("""
        CREATE TABLE clientes AS
        SELECT * FROM (VALUES
            ('12345678901', 'joao@email.com', '(11) 91234-5678', 'Joao Silva'),
            ('98765432109', 'maria@test.com.br', '(21) 99876-5432', 'Maria Santos'),
            ('11122233344', 'pedro@empresa.org', NULL, 'Pedro Costa'),
            ('55566677788', NULL, '(31) 98765-4321', 'Ana Lima')
        ) AS t(cpf, email, telefone, nome)
    """)
    return "clientes"


# ── Detecção de PII ─────────────────────────────────────────────────


class TestDetectarPiiColunas:
    def test_detecta_cpf(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.detectar_pii(tabela_com_pii, conexao)
        colunas_pii = {r["coluna"]: r["tipos"] for r in resultado}
        assert "CPF" in colunas_pii["cpf"]

    def test_detecta_email(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.detectar_pii(tabela_com_pii, conexao)
        colunas_pii = {r["coluna"]: r["tipos"] for r in resultado}
        assert "EMAIL" in colunas_pii["email"]

    def test_detecta_telefone(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.detectar_pii(tabela_com_pii, conexao)
        colunas_pii = {r["coluna"]: r["tipos"] for r in resultado}
        assert "TELEFONE" in colunas_pii["telefone"]

    def test_coluna_sem_pii(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.detectar_pii(tabela_com_pii, conexao)
        colunas_pii = {r["coluna"]: r["tipos"] for r in resultado}
        assert colunas_pii["nome"] == []

    def test_retorna_lista(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.detectar_pii(tabela_com_pii, conexao)
        assert isinstance(resultado, list)
        assert len(resultado) == 4  # 4 colunas


# ── Mascaramento de CPF ─────────────────────────────────────────────


class TestMascararCpf:
    def test_mascara_cpf(self, anonymizer, conexao, tabela_com_pii):
        conexao.execute("CREATE TABLE test_cpf AS SELECT '12345678901' AS cpf")
        anonymizer._mascarar_coluna("test_cpf", "cpf", "CPF", conexao)
        resultado = conexao.execute("SELECT cpf FROM test_cpf").fetchone()[0]
        assert "12345678901" not in resultado
        assert "***" in resultado

    def test_preserva_ultimos_digitos(self, anonymizer, conexao, tabela_com_pii):
        conexao.execute("CREATE TABLE test_cpf2 AS SELECT '12345678901' AS cpf")
        anonymizer._mascarar_coluna("test_cpf2", "cpf", "CPF", conexao)
        resultado = conexao.execute("SELECT cpf FROM test_cpf2").fetchone()[0]
        assert resultado.endswith("01")


# ── Hash de email ────────────────────────────────────────────────────


class TestHashEmail:
    def test_hash_email(self, anonymizer, conexao, tabela_com_pii):
        conexao.execute("CREATE TABLE test_email AS SELECT 'user@example.com' AS email")
        anonymizer._mascarar_coluna("test_email", "email", "EMAIL", conexao)
        resultado = conexao.execute("SELECT email FROM test_email").fetchone()[0]
        assert "user@example.com" not in resultado
        assert len(resultado) > 10  # hash é longo

    def test_hash_preserva_unicidade(self, anonymizer, conexao):
        conexao.execute("""
            CREATE TABLE test_email2 AS
            SELECT * FROM (VALUES ('a@test.com'), ('b@test.com'))
            AS t(email)
        """)
        anonymizer._mascarar_coluna("test_email2", "email", "EMAIL", conexao)
        resultados = conexao.execute("SELECT email FROM test_email2").fetchall()
        assert resultados[0][0] != resultados[1][0]


# ── Mascaramento de telefone ────────────────────────────────────────


class TestMascararTelefone:
    def test_mascara_telefone(self, anonymizer, conexao):
        conexao.execute("CREATE TABLE test_tel AS SELECT '(11) 91234-5678' AS telefone")
        anonymizer._mascarar_coluna("test_tel", "telefone", "TELEFONE", conexao)
        resultado = conexao.execute("SELECT telefone FROM test_tel").fetchone()[0]
        assert "91234" not in resultado
        assert "****" in resultado


# ── Anonimização completa ────────────────────────────────────────────


class TestAnonimizarTabela:
    def test_cria_tabela_anon(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.anonimizar(tabela_com_pii, conexao)
        cursor = conexao.cursor()
        tabelas = [r[0] for r in cursor.execute("SHOW TABLES").fetchall()]
        assert "clientes_anon" in tabelas

    def test_nao_modifica_original(self, anonymizer, conexao, tabela_com_pii):
        anonymizer.anonimizar(tabela_com_pii, conexao)
        original = conexao.execute("SELECT cpf FROM clientes LIMIT 1").fetchone()[0]
        assert original == "12345678901"

    def test_cpf_anonimizado(self, anonymizer, conexao, tabela_com_pii):
        anonymizer.anonimizar(tabela_com_pii, conexao)
        anon = conexao.execute("SELECT cpf FROM clientes_anon LIMIT 1").fetchone()[0]
        assert "12345678901" not in anon

    def test_email_anonimizado(self, anonymizer, conexao, tabela_com_pii):
        anonymizer.anonimizar(tabela_com_pii, conexao)
        anon = conexao.execute("SELECT email FROM clientes_anon LIMIT 1").fetchone()[0]
        assert "joao@email.com" not in anon

    def test_nome_nao_mudou(self, anonymizer, conexao, tabela_com_pii):
        anonymizer.anonimizar(tabela_com_pii, conexao)
        original = conexao.execute("SELECT nome FROM clientes LIMIT 1").fetchone()[0]
        anon = conexao.execute("SELECT nome FROM clientes_anon LIMIT 1").fetchone()[0]
        assert original == anon

    def test_retorno_dict(self, anonymizer, conexao, tabela_com_pii):
        resultado = anonymizer.anonimizar(tabela_com_pii, conexao)
        assert "tabela_resultado" in resultado
        assert "colunas_anonimizadas" in resultado
        assert len(resultado["colunas_anonimizadas"]) > 0
