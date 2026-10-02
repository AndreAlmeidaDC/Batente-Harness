"""Ratchet de lint: a dívida estática pode diminuir, nunca aumentar (T191).

A seleção crítica do ruff (`E9,F63,F7,F82,F811`) é o gate do CI, mas o
código tem uma dívida conhecida de lint mais estrito (`E,F,W,B,UP,I`).
Este script transforma essa dívida em um número verificável:

* roda ``ruff check --select E,F,W,B,UP,I --statistics``;
* compara com ``scripts/lint-baseline.txt``;
* **falha** se alguma regra aumentar ou se surgir regra nova;
* passa quando a contagem cai (e sugere ``--update``).

Uso:
    uv run python scripts/lint_ratchet.py            # gate (CI)
    uv run python scripts/lint_ratchet.py --show     # só relatório
    uv run python scripts/lint_ratchet.py --update   # grava novo baseline
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

SELECT_ESTRITO = "E,F,W,B,UP,I"
RAIZ = Path(__file__).resolve().parent.parent
BASELINE = RAIZ / "scripts" / "lint-baseline.txt"
# "214 F401  [-] unused-import" -> ("F401", 214)
LINHA_REGRA = re.compile(r"^(?P<total>\d+)\s+(?P<codigo>[A-Z]+\d+)\s")


def executar_ruff(*extra: str) -> str:
    """Chama o ruff do ambiente atual e devolve a saída de `--statistics`."""
    comando = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--select",
        SELECT_ESTRITO,
        "--statistics",
        ".",
    ]
    resultado = subprocess.run(
        [*comando, *extra],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if resultado.returncode not in (0, 1):  # 0 = limpo, 1 = achados
        raise SystemExit(f"ruff falhou ({resultado.returncode}): {resultado.stderr.strip()}")
    return resultado.stdout


def ler_contagens(saida: str) -> dict[str, int]:
    """Extrai ``{regra: quantidade}`` do relatório de `--statistics`."""
    contagens: dict[str, int] = {}
    for linha in saida.splitlines():
        achado = LINHA_REGRA.match(linha.strip())
        if achado:
            contagens[achado.group("codigo")] = int(achado.group("total"))
    return contagens


def ler_baseline() -> dict[str, int]:
    """Lê o baseline gravado (arquivo vazio = dívida zero)."""
    if not BASELINE.exists():
        return {}
    contagens: dict[str, int] = {}
    for linha in BASELINE.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        codigo, _, total = linha.partition(" ")
        contagens[codigo.strip()] = int(total.strip())
    return contagens


def gravar_baseline(contagens: dict[str, int]) -> None:
    """Grava o baseline de forma ordenada e legível."""
    linhas = [
        "# Baseline do ratchet de lint (T191) — gerado por scripts/lint_ratchet.py --update",
        f"# seleção: {SELECT_ESTRITO} · comando: ruff check --select {SELECT_ESTRITO} --statistics .",
        "# Formato: CODIGO QUANTIDADE",
    ]
    linhas += [f"{codigo} {quantidade}" for codigo, quantidade in sorted(contagens.items())]
    BASELINE.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main() -> int:
    """Compara a dívida atual com o baseline e decide o resultado do gate."""
    parser = argparse.ArgumentParser(description="Ratchet de lint do projeto")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--update", action="store_true", help="grava o baseline atual")
    grupo.add_argument("--show", action="store_true", help="mostra o relatório e não falha")
    args = parser.parse_args()

    atual = ler_contagens(executar_ruff())
    baseline = ler_baseline()
    total_atual, total_base = sum(atual.values()), sum(baseline.values())

    print(f"Dívida de lint ({SELECT_ESTRITO}): {total_atual} achados (baseline: {total_base})")

    if args.update:
        gravar_baseline(atual)
        print(f"Baseline gravado em {BASELINE.relative_to(RAIZ)}")
        return 0

    if args.show:
        for codigo, quantidade in sorted(atual.items()):
            marca = (
                "="
                if quantidade == baseline.get(codigo)
                else ("+" if quantidade > baseline.get(codigo, 0) else "-")
            )
            print(f"  {marca} {codigo}: {quantidade} (baseline {baseline.get(codigo, 0)})")
        return 0

    regressoes = {
        codigo: (baseline.get(codigo, 0), quantidade)
        for codigo, quantidade in atual.items()
        if quantidade > baseline.get(codigo, 0)
    }
    if regressoes:
        print("ERRO: a dívida de lint aumentou (gate de T191):", file=sys.stderr)
        for codigo, (antes, agora) in sorted(regressoes.items()):
            print(f"  {codigo}: {antes} -> {agora}", file=sys.stderr)
        print(
            "Corrija os achados novos ou, se o baseline está errado, "
            "rode: uv run python scripts/lint_ratchet.py --update",
            file=sys.stderr,
        )
        return 1

    if total_atual < total_base:
        print("Dívida de lint abaixo do baseline — rode --update para congelar o ganho.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
