# TRACE: 008-alta-coesao-baixo-acoplamento | Watchdog de orçamento por sessão. | sha256:aa6c63c3
"""Watchdog de orçamento por sessão.

Interrompe a sessão quando o custo acumulado excede o limite ou quando o
número de turnos passa do máximo, evitando gastos descontrolados.
"""

import logging

logger = logging.getLogger(__name__)


class ObservadorDeCusto:
    """Valida limites de custo e turnos da sessão."""

    @staticmethod
    def dentro_do_orcamento(sessao):
        """True se o custo acumulado está abaixo do limite da sessão."""
        return sessao.accumulated_cost <= sessao.budget_limit

    @staticmethod
    def dentro_dos_turnos(sessao):
        """True se o turno atual não excedeu o máximo."""
        return sessao.current_turn < sessao.max_turns

    def avaliar(self, sessao):
        """Retorna (ok, motivo). Falha interrompe a execução."""
        if not self.dentro_do_orcamento(sessao):
            return False, f"orçamento excedido: {sessao.accumulated_cost} > {sessao.budget_limit}"
        if not self.dentro_dos_turnos(sessao):
            return False, "máximo de turnos atingido"
        return True, "ok"
