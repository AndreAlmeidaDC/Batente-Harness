# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da tool ''executar_codigo_sandbox'': delegação fail-closed (T136). | sha256:e2ff8d4f
"""Testes da tool ``executar_codigo_sandbox``: delegação fail-closed (T136).

Cobre: delegação ao gateway único (sem subprocess próprio), resultado
``provider="nenhum"`` quando o provedor está indisponível (código nunca roda
no processo principal) e workspace derivado do ctx do tenant (T135).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from permissoes.sandbox import SandboxIndisponivel
from plugin.nativos.data_scientist.tools.executar_codigo_sandbox import (
    executar_codigo_sandbox,
)


def test_delega_para_o_gateway(monkeypatch):
    import permissoes.sandbox as sandbox_mod

    capturado: dict = {}

    class _FakeSandbox:
        def executar_codigo(self, codigo, *, dependencias=None, timeout=60, workspace=None):
            capturado.update(
                codigo=codigo,
                dependencias=dependencias,
                timeout=timeout,
                workspace=workspace,
            )
            return {
                "sucesso": True,
                "stdout": "2",
                "stderr": "",
                "retorno": 0,
                "provider": "docker",
            }

    monkeypatch.setattr(sandbox_mod, "obter_sandbox", lambda: _FakeSandbox())
    resultado = executar_codigo_sandbox("print(1+1)", dependencias=["pandas"])
    assert resultado["sucesso"] is True
    assert resultado["provider"] == "docker"
    assert capturado["codigo"] == "print(1+1)"
    assert capturado["dependencias"] == ["pandas"]
    assert capturado["timeout"] == 60
    assert capturado["workspace"] is None


def test_provedor_indisponivel_retorna_erro_sem_executar(monkeypatch):
    import permissoes.sandbox as sandbox_mod

    def _indisponivel():
        raise SandboxIndisponivel("Docker indisponível no ambiente.")

    monkeypatch.setattr(sandbox_mod, "obter_sandbox", _indisponivel)
    resultado = executar_codigo_sandbox("import os; os.system('id')")
    assert resultado["sucesso"] is False
    assert resultado["provider"] == "nenhum"
    assert resultado["retorno"] == -1
    assert "erro" in resultado


def test_workspace_vem_do_ctx_do_tenant(tmp_path, settings, monkeypatch):
    import permissoes.sandbox as sandbox_mod

    capturado: dict = {}

    class _FakeSandbox:
        def executar_codigo(self, codigo, *, dependencias=None, timeout=60, workspace=None):
            capturado["workspace"] = workspace
            return {"sucesso": True, "retorno": 0, "provider": "docker"}

    monkeypatch.setattr(sandbox_mod, "obter_sandbox", lambda: _FakeSandbox())

    settings.SANDBOX_BASE = tmp_path / "sandbox"
    raiz = Path(settings.SANDBOX_BASE) / "t136plugin" / "d9"
    raiz.mkdir(parents=True, exist_ok=True)
    try:
        executar_codigo_sandbox(
            "print(1)",
            ctx={"tenant_id": "t136plugin", "department_id": "d9"},
        )
        assert capturado["workspace"] == str(raiz)
    finally:
        shutil.rmtree(tmp_path / "sandbox", ignore_errors=True)

    executar_codigo_sandbox("print(1)", ctx={"tenant_id": "t136inexistente", "department_id": "1"})
    assert capturado["workspace"] is None
