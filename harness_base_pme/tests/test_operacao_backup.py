# TRACE: 008-alta-coesao-baixo-acoplamento | Backup, restore e rollback (T197). | sha256:7e8fd797
"""Backup, restore e rollback (T197).

A recuperação precisa ser **testável**: os scripts existem, são sintaticamente
válidos, não tocam produção no drill e o artefato de backup fica fora do Git e
da imagem. O drill completo (com Postgres) é operação do runbook, não do CI.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
BACKUP = RAIZ / "scripts" / "backup.sh"
DRILL = RAIZ / "scripts" / "restore_drill.sh"


def _bash_disponivel() -> bool:
    """Bash no ambiente (o CI roda em Linux)."""
    return shutil.which("bash") is not None


@pytest.mark.skipif(not _bash_disponivel(), reason="bash indisponível")
@pytest.mark.parametrize("script", [BACKUP, DRILL])
def test_script_e_sintaticamente_valido(script):
    """`bash -n` passa: o runbook não pode citar um script quebrado."""
    assert script.exists(), script

    resultado = subprocess.run(
        ["bash", "-n", str(script)], capture_output=True, text=True, check=False
    )

    assert resultado.returncode == 0, resultado.stderr


def test_backup_usa_pg_dump_custom_e_gera_manifesto():
    """Dump em formato custom + manifesto com sha256 e contagens."""
    texto = BACKUP.read_text(encoding="utf-8")

    assert "pg_dump" in texto
    assert "-Fc" in texto
    assert "manifest.json" in texto
    assert "sha256" in texto
    # Contagem exata: n_live_tup do catálogo é estimativa e invalidaria o drill.
    consulta = "\n".join(linha for linha in texto.splitlines() if not linha.strip().startswith("#"))
    assert "count(*)" in texto
    assert "pg_tables" in texto
    assert "SELECT n_live_tup" not in consulta and "n_live_tup |" not in consulta


def test_backup_aborta_se_o_dump_sair_vazio():
    """Dump vazio não pode substituir o último backup bom."""
    texto = BACKUP.read_text(encoding="utf-8")

    assert "-s" in texto and "vazio" in texto
    assert "ROTACAO" in texto and "KEEP_BACKUPS" in texto


def test_drill_restaura_em_banco_descartavel_e_nao_toca_producao():
    """O drill cria e dropa `harness_restore_check`; produção é intocada."""
    texto = DRILL.read_text(encoding="utf-8")

    assert "harness_restore_check" in texto
    assert "DROP DATABASE IF EXISTS" in texto
    assert "pg_restore" in texto
    assert "--exit-on-error" in texto
    # O nome do banco de produção não pode estar hardcoded no drill.
    assert "harness_base_pme" not in texto


def test_drill_valida_integridade_e_conferencia_de_linhas():
    """sha256 antes de restaurar e comparação por tabela depois."""
    texto = DRILL.read_text(encoding="utf-8")

    assert "sha256sum" in texto
    assert "integridade" in texto
    assert "manifesto" in texto
    assert "DRILL OK" in texto and "DRILL FALHOU" in texto


def test_backups_ficam_fora_do_git_e_da_imagem():
    """O dump tem dados de todos os tenants: nunca versionado nem embarcado."""
    gitignore = (RAIZ / ".gitignore").read_text(encoding="utf-8")
    dockerignore = (RAIZ / ".dockerignore").read_text(encoding="utf-8")

    assert "backups/" in gitignore
    assert "backups/" in dockerignore


def test_runbook_documenta_o_ciclo_completo():
    """Backup, drill, restore, rollback e upgrade documentados (T197/T198)."""
    runbook = (RAIZ / "docs" / "operacao.md").read_text(encoding="utf-8")

    for trecho in (
        "scripts/backup.sh",
        "scripts/restore_drill.sh",
        "scripts/smoke_release.sh",
        "Rollback",
        "Upgrade",
        "harness_restore_check",
    ):
        assert trecho in runbook, trecho
