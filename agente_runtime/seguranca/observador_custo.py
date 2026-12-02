# TRACE: 008-alta-coesao-baixo-acoplamento | Watchdog de orçamento por sessão. | sha256:50b6bc49
"""Watchdog de orçamento por sessão.

Interrompe a sessão apenas quando o custo acumulado excede o limite.
O controle de turnos deixou de ser trava na abertura da sessão: agora é um
aviso não-bloqueante por input (``limite_aviso_turnos``), aplicado dentro do
grafo (``DecidirNode``/``LimiteNode``), e não um limite da sessão aberta.
"""

import logging

logger = logging.getLogger(__name__)


class ObservadorDeCusto:
    """Valida limite de orçamento da sessão."""

    @staticmethod
    def dentro_do_orcamento(sessao):
        """True se o custo acumulado está abaixo do limite da sessão."""
        return sessao.accumulated_cost <= sessao.budget_limit

    def avaliar(self, sessao):
        """Retorna (ok, motivo). Falha interrompe a execução.

        Só o orçamento é verificado aqui; turnos não travam a abertura da
        sessão (aviso não-bloqueante por input é tratado no grafo).
        """
        if not self.dentro_do_orcamento(sessao):
            return False, f"orçamento excedido: {sessao.accumulated_cost} > {sessao.budget_limit}"
        return True, "ok"
