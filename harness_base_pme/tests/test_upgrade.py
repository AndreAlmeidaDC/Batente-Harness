# TRACE: 008-alta-coesao-baixo-acoplamento | Upgrade reversível e retenção de dados (T198). | sha256:74ec86bb
"""Upgrade reversível e retenção de dados (T198).

Um upgrade precisa ser: previsível (mostra o plano antes), protegido (backup
obrigatório), reversível (troca de tag) e **não destrutivo** (nada de dado
de tenant é apagado).
"""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
UPGRADE = RAIZ / "scripts" / "upgrade.sh"


def _bash_disponivel() -> bool:
    """Bash no ambiente (o CI roda em Linux)."""
    return shutil.which("bash") is not None


@pytest.mark.skipif(not _bash_disponivel(), reason="bash indisponível")
def test_upgrade_e_sintaticamente_valido():
    """`bash -n` passa: o runbook não pode citar um script quebrado."""
    resultado = subprocess.run(
        ["bash", "-n", str(UPGRADE)], capture_output=True, text=True, check=False
    )

    assert resultado.returncode == 0, resultado.stderr


@pytest.mark.skipif(not _bash_disponivel(), reason="bash indisponível")
def test_upgrade_sem_argumentos_ou_sem_env_falha_com_mensagem(tmp_path):
    """Falha cedo e com texto, antes de tocar em qualquer container.

    Roda uma cópia espelhada em diretório temporário (o script deriva a raiz
    da própria localização, ``upgrade.sh:22``), para o resultado não depender
    de existir ``.env`` na máquina do desenvolvedor — só no CI, que não tem.
    """
    destino = tmp_path / "scripts"
    destino.mkdir()
    shutil.copy(UPGRADE, destino / "upgrade.sh")
    resultado = subprocess.run(
        ["bash", str(destino / "upgrade.sh"), "--versao", "9.9.9"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert resultado.returncode != 0
    assert ".env ausente" in (resultado.stderr + resultado.stdout)


def test_upgrade_exige_backup_antes_de_escrever():
    """O backup é etapa obrigatória (há `--sem-backup` explícito para teste)."""
    texto = UPGRADE.read_text(encoding="utf-8")

    assert "scripts/backup.sh" in texto
    assert "--sem-backup" in texto
    ordem_backup = texto.index("scripts/backup.sh")
    ordem_build = texto.index("docker compose build app")
    ordem_migrate = texto.index("docker compose run --rm -T migrate")
    assert ordem_backup < ordem_build < ordem_migrate


def test_upgrade_mostra_o_plano_de_migrations_antes_de_aplicar():
    """`migrate --plan` antes de `migrate`: o operador vê o que vai mudar."""
    texto = UPGRADE.read_text(encoding="utf-8")

    assert "migrate --plan" in texto
    assert texto.index("migrate --plan") < texto.index("run --rm -T migrate")


def test_upgrade_registra_versao_anterior_para_rollback():
    """O rollback por tag precisa saber de onde veio."""
    texto = UPGRADE.read_text(encoding="utf-8")

    assert ".upgrade-estado" in texto
    assert "--rollback" in texto
    assert "versao_anterior" in texto


def test_upgrade_nao_apaga_dados_de_tenant():
    """Nenhuma remoção de estado de negócio no caminho de upgrade (T198)."""
    texto = UPGRADE.read_text(encoding="utf-8")

    for proibido in ("rm -rf data", "rm -rf /app/data", "docker volume rm", "DROP DATABASE"):
        assert proibido not in texto, proibido


def test_upgrade_confere_versao_e_saude_ao_final():
    """Health com `versao` é o critério de sucesso do upgrade."""
    texto = UPGRADE.read_text(encoding="utf-8")

    assert "/health/" in texto
    assert '"versao"' in texto or "versao" in texto
    assert "upgrade.sh --rollback" in texto  # caminho de escape documentado no erro


def test_arquivo_de_estado_do_upgrade_fora_do_git_e_da_imagem():
    """`.upgrade-estado` é estado de runtime."""
    assert ".upgrade-estado" in (RAIZ / ".gitignore").read_text(encoding="utf-8")
    assert ".upgrade-estado" in (RAIZ / ".dockerignore").read_text(encoding="utf-8")


def test_runbook_descreve_retencao_de_dados_no_upgrade():
    """Cada tipo de dado tem comportamento declarado no upgrade (T198)."""
    runbook = (RAIZ / "docs" / "operacao.md").read_text(encoding="utf-8")

    for trecho in (
        "scripts/upgrade.sh",
        "Retenção de dados no upgrade",
        "EpochDB",
        "OBSERVABILIDADE_RETENCAO_TOTAL_DIAS",
        "compliance_run --dry-run",
    ):
        assert trecho in runbook, trecho
