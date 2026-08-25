"""Template tags personalizadas do app plugin."""

import json
from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name="to_json")
def to_json(value):
    """
    Converte um valor para JSON formatado.

    Uso: {{ value|to_json }}
    """
    try:
        return mark_safe(json.dumps(value, indent=2, ensure_ascii=False))
    except (TypeError, ValueError):
        return str(value)


@register.filter(name="to_json_compact")
def to_json_compact(value):
    """
    Converte um valor para JSON compacto.

    Uso: {{ value|to_json_compact }}
    """
    try:
        return mark_safe(json.dumps(value, ensure_ascii=False))
    except (TypeError, ValueError):
        return str(value)
