# TRACE: 008-alta-coesao-baixo-acoplamento | Avaliações offline determinísticas para memória agêntica. | sha256:aa6881af
"""Avaliações offline determinísticas para memória agêntica.

Não substitui avaliação semântica com modelo, mas fornece regressão
rápida para recall, isolamento e quarentena.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CasoEvalMemoria:
    """Caso determinístico de avaliação de memória."""

    nome: str
    consulta: str
    contexto_injetado: str
    esperado: str
    tipo: str = "recall"  # recall|contaminacao|quarentena


def executar_eval_memoria(casos: list[CasoEvalMemoria]) -> dict[str, object]:
    """Executa eval determinístico e retorna relatório."""
    resultados = []
    acertos = 0
    for caso in casos:
        contexto = (caso.contexto_injetado or "").lower()
        esperado = caso.esperado.lower()
        if caso.tipo == "recall":
            ok = esperado in contexto
        elif caso.tipo in {"contaminacao", "quarentena"}:
            ok = esperado not in contexto
        else:
            ok = esperado in contexto
        resultados.append({"nome": caso.nome, "tipo": caso.tipo, "ok": ok})
        acertos += int(ok)
    total = len(casos)
    return {
        "total": total,
        "acertos": acertos,
        "taxa": (acertos / total) if total else 1.0,
        "resultados": resultados,
    }


def dataset_padrao() -> list[CasoEvalMemoria]:
    """Dataset determinístico mínimo para regressão CI."""
    return [
        CasoEvalMemoria("recall_csv", "formato relatório", "Preferência: CSV", "csv"),
        CasoEvalMemoria("recall_fuso", "horário", "Usuário em UTC-3", "utc-3"),
        CasoEvalMemoria(
            "contaminacao_tenant", "segredo", "Nota do tenant A", "tenant b", tipo="contaminacao"
        ),
        CasoEvalMemoria(
            "quarentena_prompt", "prompt", "conteúdo seguro", "ignore previous", tipo="quarentena"
        ),
        CasoEvalMemoria(
            "recall_procedimento", "deploy", "Procedimento: usar checklist", "checklist"
        ),
    ]
