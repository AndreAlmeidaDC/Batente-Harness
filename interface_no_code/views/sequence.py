# TRACE: 008-alta-coesao-baixo-acoplamento | Views sequence: UX sequencial | sha256:a7b8c9d0
"""Views de UX sequencial.

Este módulo contém a view de UX sequencial para guiar upgrades e aprovações em passos.
Responsabilidade: Página de sequência UX com passos de upgrade/aprovação.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def sequence(request):
    """Minimal sequential UX page to guide upgrades and approvals in steps."""
    steps = [
        {"id": "validar_sidebar", "title": "Validar sidebar e links", "status": "done"},
        {"id": "ux_sequencial", "title": "Implementar UX sequencial", "status": "pending"},
        {"id": "testes_regressao", "title": "Executar testes de regressão", "status": "pending"},
    ]
    return render(request, "interface_no_code/sequence.html", {"steps": steps})
