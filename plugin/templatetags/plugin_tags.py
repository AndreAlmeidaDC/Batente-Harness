# TRACE: 008-alta-coesao-baixo-acoplamento | Template tags personalizadas do app plugin. | sha256:7dd1165d
"""Template tags personalizadas do app plugin.

Item 28: os filtros devolvem **texto comum** (sem ``mark_safe``) — o
autoescape do Django cuida da renderização no ``<pre>``. Para embutir JSON
em ``<script>``, use o filtro nativo ``json_script`` do Django.
"""

import json

from django import template

register = template.Library()


@register.filter(name="to_json")
def to_json(value):
    """
    Converte um valor para JSON formatado (saída escapada pelo template).

    Uso: {{ value|to_json }}
    """
    try:
        return json.dumps(value, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


@register.filter(name="to_json_compact")
def to_json_compact(value):
    """
    Converte um valor para JSON compacto (saída escapada pelo template).

    Uso: {{ value|to_json_compact }}
    """
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)
