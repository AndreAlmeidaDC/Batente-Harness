# TRACE: 008-alta-coesao-baixo-acoplamento | Anti-Runaway Engine: detecta loops repetitivos na sessão. | sha256:3ea75cb9
"""Anti-Runaway Engine: detecta loops repetitivos na sessão.

Compara os últimos passos para identificar repetição de (ferramenta +
argumentos). Se o padrão se repetir além do limite, marca a sessão
para intervenção.
"""

import logging

from collections import Counter

logger = logging.getLogger(__name__)

LIMITE_REPETICOES = 3


class AntiRunaway:
    """Detecta loops de repetição nas últimas ações da sessão."""

    def __init__(self, limite=LIMITE_REPETICOES):
        self.limite = limite

    def verificar(self, passos_recentes):
        """Recebe lista de tuplas (tool, args) e retorna (em_loop, motivo)."""
        if len(passos_recentes) < self.limite * 2:
            return False, "sequência curta"

        ultimas = passos_recentes[-self.limite * 2 :]
        metade = len(ultimas) // 2
        if ultimas[:metade] == ultimas[metade:]:
            logger.warning("Loop detectado: %s", ultimas)
            return True, "mesmo padrão repetido duas vezes consecutivas"

        contagem = Counter(passos_recentes)
        mais_comum = contagem.most_common(1)
        if mais_comum and mais_comum[0][1] >= self.limite * 2:
            return True, f"repetição de {mais_comum[0][0]} sem progresso"

        return False, "sem loop"
