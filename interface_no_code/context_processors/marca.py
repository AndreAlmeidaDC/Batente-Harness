# TRACE: 008-alta-coesao-baixo-acoplamento | Contexto da marca Batente para templates. | sha256:marca-001
"""Context processor da identidade da marca Batente.

Expoe constantes unicas de marca (nome, slogan oficial e slogan informal) para
todos os templates, evitando hardcode de strings da marca em cada tela.
"""

from django.conf import settings


def marca(request):
    """Variáveis de marca disponíveis em todo template."""
    return {
        "site_nome": getattr(settings, "SITE_NOME", "Batente"),
        "site_slogan_oficial": getattr(settings, "SITE_SLOGAN_OFICIAL", "IA que pega no Batente"),
        "site_slogan_informal": getattr(settings, "SITE_SLOGAN_INFORMAL", "Bora pro batente!"),
    }
