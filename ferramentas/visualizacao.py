# TRACE: 008-alta-coesao-baixo-acoplamento | Geração de visualizações (tool ''gerar_visualizacao''). | sha256:58c89d70
"""Geração de visualizações (tool ``gerar_visualizacao``).

Converte um conjunto de dados tabulares em um fragmento HTML autocontido
com gráfico SVG (barra, linha ou pizza). Sem dependências externas de
javascript; determinístico e auditável.
"""

from __future__ import annotations

import html
import json


def _numero(valor) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def _rotulo(valor, largura: int = 18) -> str:
    texto = str(valor)
    return texto[:largura] + "…" if len(texto) > largura else texto


def _gerar_barras(dados: list[dict], rotulo: str, valor: str) -> str:
    largura = 620
    altura = max(220, 60 + len(dados) * 32)
    max_v = max((_numero(d["_valor"]) for d in dados), default=1) or 1
    pad = 110
    base = altura - 30
    partes = [
        f'<svg viewBox="0 0 {largura} {altura}" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" style="width:100%;height:auto;font-family:sans-serif">'
    ]
    partes.append(
        f'<line x1="{pad}" y1="{base}" x2="{largura - 20}" y2="{base}" stroke="#94a3b8" stroke-width="1"/>'
    )
    y = 0
    for item in dados:
        valor_i = _numero(item["_valor"])
        barra_largura = max(2.0, (valor_i / max_v) * (largura - pad - 40))
        y_atual = base - 20 - y * 32
        cor = "#10b981" if valor_i >= 0 else "#ef4444"
        partes.append(
            f'<rect x="{pad + 8}" y="{y_atual - 14}" width="{barra_largura:.1f}" height="16" fill="{cor}" rx="2"/>'
        )
        partes.append(
            f'<text x="{pad - 8}" y="{y_atual}" text-anchor="end" font-size="11" fill="#475569">{html.escape(_rotulo(item["_rotulo"]))}</text>'
        )
        partes.append(
            f'<text x="{pad + barra_largura + 14:.1f}" y="{y_atual}" font-size="11" fill="#0f172a">{valor_i:g}</text>'
        )
        y += 1
    partes.append("</svg>")
    return "".join(partes)


def _gerar_linha(dados: list[dict], rotulo: str, valor: str) -> str:
    largura = 620
    altura = 240
    xs = list(range(len(dados)))
    vals = [_numero(d["_valor"]) for d in dados]
    if not vals:
        return _gerar_barras(dados, rotulo, valor)
    minimo, maximo = min(vals), max(vals)
    faixa = (maximo - minimo) or 1
    pad_esq = 50
    pad_dir = 40
    area_x = largura - pad_esq - pad_dir
    base_y = 200
    topo_y = 30
    pontos = []
    for i, v in enumerate(vals):
        px = pad_esq + (xs[i] / max(len(dados) - 1, 1)) * area_x
        py = topo_y + (1 - (v - minimo) / faixa) * (base_y - topo_y)
        pontos.append(f"{px:.1f},{py:.1f}")
    partes = [
        f'<svg viewBox="0 0 {largura} {altura}" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'style="width:100%;height:auto;font-family:sans-serif">',
        f'<polyline points="{" ".join(pontos)}" fill="none" stroke="#10b981" stroke-width="2"/>',
        f'<line x1="{pad_esq}" y1="{base_y}" x2="{largura - pad_dir}" y2="{base_y}" stroke="#94a3b8" stroke-width="1"/>',
    ]
    for i, (item, py) in enumerate(zip(dados, [float(p.split(",")[1]) for p in pontos])):
        px = pad_esq + (xs[i] / max(len(dados) - 1, 1)) * area_x
        partes.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="#0f172a"/>')
        if i % max(1, len(dados) // 8) == 0:
            partes.append(
                f'<text x="{px:.1f}" y="222" font-size="10" fill="#475569" text-anchor="middle">{html.escape(_rotulo(item["_rotulo"], 10))}</text>'
            )
    partes.append("</svg>")
    return "".join(partes)


def _gerar_pizza(dados: list[dict], rotulo: str, valor: str) -> str:
    total = sum(_numero(d["_valor"]) for d in dados) or 1
    cx = 140
    cy = 130
    raio = 90
    angulo_atual = 0
    cores = ["#10b981", "#f59e0b", "#6366f1", "#ef4444", "#0ea5e9", "#84cc16", "#a855f7"]
    partes = [
        f'<svg viewBox="0 0 420 260" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'style="width:100%;height:auto;font-family:sans-serif">'
    ]
    for i, item in enumerate(dados):
        fatia = _numero(item["_valor"]) / total
        angulo_fim = angulo_atual + fatia * 360
        a1 = angulo_atual + 90
        a2 = angulo_fim + 90
        import math

        x1 = cx + raio * math.cos(math.radians(a1))
        y1 = cy - raio * math.sin(math.radians(a1))
        x2 = cx + raio * math.cos(math.radians(a2))
        y2 = cy - raio * math.sin(math.radians(a2))
        grande = 1 if fatia > 0.5 else 0
        cor = cores[i % len(cores)]
        partes.append(
            f'<path d="M{cx},{cy} L{x1:.1f},{y1:.1f} A{raio},{raio} 0 {grande} 1 {x2:.1f},{y2:.1f} Z" fill="{cor}"/>'
        )
        legenda_y = 20 + i * 20
        partes.append(
            f'<rect x="270" y="{legenda_y - 11}" width="12" height="12" fill="{cor}" rx="2"/>'
        )
        partes.append(
            f'<text x="288" y="{legenda_y}" font-size="11" fill="#0f172a">{html.escape(_rotulo(item["_rotulo"], 24))} ({fatia * 100:.1f}%)</text>'
        )
        angulo_atual = angulo_fim
    partes.append("</svg>")
    return "".join(partes)


def gerar_html(dados: list[dict], tipo: str = "barra", titulo: str = "") -> str:
    """Gera um fragmento HTML autocontido com o gráfico SVG.

    Args:
        dados: lista de dicts com ``_rotulo`` e ``_valor`` (normalizados).
        tipo: ``barra``, ``linha`` ou ``pizza``.
        titulo: título opcional do gráfico.
    """
    if tipo == "linha":
        corpo = _gerar_linha(dados, "_rotulo", "_valor")
    elif tipo == "pizza":
        corpo = _gerar_pizza(dados, "_rotulo", "_valor")
    else:
        corpo = _gerar_barras(dados, "_rotulo", "_valor")
    titulo_html = (
        f'<div style="font-weight:600;color:#0f172a;margin-bottom:8px">{html.escape(titulo)}</div>'
        if titulo
        else ""
    )
    return (
        '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:12px;background:#fff">'
        f"{titulo_html}{corpo}</div>"
    )


def normalizar_dados(
    linhas: list[dict], coluna_rotulo: str | None, coluna_valor: str
) -> list[dict]:
    """Extrai pares rótulo/valor de linhas tabulares para o gráfico."""
    if not linhas or not coluna_valor:
        return []
    saida = []
    for linha in linhas[:25]:
        rotulo = str(linha.get(coluna_rotulo) or f"item {len(saida) + 1}")
        saida.append({"_rotulo": rotulo, "_valor": linha.get(coluna_valor)})
    return saida


def serializar_dados(dados: list[dict]) -> str:
    """Serializa os dados do gráfico para incorporar em relatório."""
    return json.dumps(dados, ensure_ascii=False, default=str)
