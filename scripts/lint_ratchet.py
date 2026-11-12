# TRACE: 008-alta-coesao-baixo-acoplamento | Ratchet de lint: a dívida estática pode diminuir, nunca aumentar (T191). | sha256:cc091728
"""Ratchet de lint: a dívida estática pode diminuir, nunca aumentar (T191).

A seleção crítica do ruff (`E9,F63,F7,F82,F811`) é o gate do CI, mas o
código tem uma dívida conhecida de lint mais estrito (`E,F,W,B,UP,I`).
Este script transforma essa dívida em um número verificável:

* roda ``ruff check --select E,F,W,B,UP,I`` em JSON;
* compara com ``scripts/lint-baseline.txt``;
* **falha** se alguma regra aumentar ou se surgir regra nova;
* passa quando a contagem cai (e sugere ``--update``).

Exceção honesta: E501 em linhas ``# TRACE:`` (metadado de rastreabilidade
injetado pelo validador) não conta como dívida de estilo — a linha é
gerada e o conteúdo vem da matriz.

Uso:
    uv run python scripts/lint_ratchet.py            # gate (CI)
    uv run python scripts/lint_ratchet.py --show     # só relatório
    uv run python scripts/lint_ratchet.py --update   # grava novo baseline
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SELECT_ESTRITO = "E,F,W,B,UP,I"
RAIZ = Path(__file__).resolve().parent.parent
BASELINE = RAIZ / "scripts" / "lint-baseline.txt"

_cache_linhas: dict[str, list[str]] = {}


def _ler_linha(filename: str, row: int) -> str:
    """Lê a linha apontada pelo achado (cache por arquivo)."""
    if filename not in _cache_linhas:
        try:
            _cache_linhas[filename] = (
                Path(filename).read_text(encoding="utf-8", errors="replace").splitlines()
            )
        except OSError:
            _cache_linhas[filename] = []
    linhas = _cache_linhas[filename]
    return linhas[row - 1] if 0 < row <= len(linhas) else ""


def executar_ruff() -> list[dict]:
    """Chama o ruff do ambiente atual e devolve os achados em JSON."""
    comando = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--select",
        SELECT_ESTRITO,
        "--output-format",
        "json",
        ".",
    ]
    resultado = subprocess.run(
        comando,
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if resultado.returncode not in (0, 1):  # 0 = limpo, 1 = achados
        raise SystemExit(f"ruff falhou ({resultado.returncode}): {resultado.stderr.strip()}")
    return json.loads(resultado.stdout or "[]")


def contagens_de(achados: list[dict]) -> dict[str, int]:
    """Conta por regra, ignorando E501 em linhas ``# TRACE:`` (metadado)."""
    contagens: dict[str, int] = {}
    for achado in achados:
        codigo = achado.get("code", "")
        if codigo == "E501":
            row = (achado.get("location") or {}).get("row", 0)
            if _ler_linha(achado.get("filename", ""), row).lstrip().startswith("# TRACE:"):
                continue
        contagens[codigo] = contagens.get(codigo, 0) + 1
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
        f"# seleção: {SELECT_ESTRITO} · ruff check --select {SELECT_ESTRITO} (JSON)",
        "# E501 em linhas '# TRACE:' (metadado de rastreabilidade) não conta.",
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

    atual = contagens_de(executar_ruff())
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
