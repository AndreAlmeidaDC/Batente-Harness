# TRACE: 008-alta-coesao-baixo-acoplamento | Template tags customizadas para o dashboard de tarefas. | sha256:8a58b8ff
# TRACE: 008-alta-coesao-baixo-acoplamento | Template tags: filtro get_item para dicionários | sha256:pendente
"""Template tags customizadas para o dashboard de tarefas."""

from django import template

register = template.Library()


@register.filter
def get_item(dicionario, chave):
    """Acessa um item de dicionário por chave variável no template.

    Uso: ``meu_dict|get_item:minha_chave``
    Retorna lista vazia se a chave não existir ou o dicionário for None.
    """
    if dicionario is None:
        return []
    return dicionario.get(chave, [])
