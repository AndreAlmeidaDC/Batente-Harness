# TRACE: 008-alta-coesao-baixo-acoplamento | Detecção do perfil de ambiente (produção vs desenvolvimento). | sha256:682e210e
"""Detecção do perfil de ambiente (produção vs desenvolvimento).

Um único lugar decide "isto é produção?", usado pelo vault (T176) e pelos
seeds (T104/T180).

Por que não ``DEBUG``: o ``setup_test_environment()`` do Django — executado
pelo pytest-django no início da sessão — **força** ``DEBUG=False``. Um guard
baseado em DEBUGrecusaria operações legítimas de desenvolvimento durante a
suíte de testes (achado na validação conjunta da fase 7). O sinal confiável
é o módulo de settings carregado: `harness_base_pme.settings.prod` é o perfil
de produção, e é nele que o guard de configuração (T175) também roda.
"""

from __future__ import annotations

from django.conf import settings

PERFIL_PRODUCAO = "prod"


def em_producao() -> bool:
    """``True`` quando o processo roda com o perfil de produção.

    Returns:
        ``True`` se o módulo de settings é ``harness_base_pme.settings.prod``.
    """
    modulo = str(getattr(settings, "SETTINGS_MODULE", "") or "")
    return modulo.rsplit(".", 1)[-1] == PERFIL_PRODUCAO
