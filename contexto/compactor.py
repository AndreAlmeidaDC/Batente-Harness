# TRACE: 008-alta-coesao-baixo-acoplamento | Compactor de contexto em escada: truncar → podar → sumarizar. | sha256:5e2846ab
"""Compactor de contexto em escada: truncar → podar → sumarizar.

Aplicado quando o contexto excede o limite, reduzindo o histórico de
forma progressiva e registrando a operação em CompactionEvent.
"""

import logging

logger = logging.getLogger(__name__)


class CompactorDeContexto:
    """Reduz o contexto por níveis de agressividade."""

    LIMITE_CONTEXTO = 24_000

    def __init__(self, limite=LIMITE_CONTEXTO):
        self.limite = limite

    def avaliar(self, texto):
        """Retorna o nível necessário e o texto processado."""
        if len(texto) <= self.limite:
            return "nenhum", texto

        # Nível 1: truncar — corta os blocos mais voláteis primeiro.
        texto_truncado = self._truncar(texto)
        if len(texto_truncado) <= self.limite:
            return "truncate", texto_truncado

        # Nível 2: podar — remove blocos marcados como dispensáveis.
        texto_podado = self._podar(texto_truncado)
        if len(texto_podado) <= self.limite:
            return "prune", texto_podado

        # Nível 3: sumarizar — deixa apenas o essencial.
        return "summarize", self._sumarizar(texto_podado)

    def _truncar(self, texto):
        linhas = texto.splitlines()
        metade = len(linhas) // 2
        return "\n".join(linhas[: metade // 2] + linhas[metade:])

    def _podar(self, texto):
        return "\n".join(
            linha for linha in texto.splitlines() if not linha.lstrip().startswith("[descarte]")
        )

    def _sumarizar(self, texto):
        return texto[: self.limite // 2]

    def registrar(self, sessao, nivel, tokens_salvos):
        """Registra o evento de compactação na auditoria."""
        from contexto.models import CompactionEvent

        CompactionEvent.objects.create(
            session=sessao, level=nivel, reason="contexto_excedente", tokens_saved=tokens_salvos
        )
        logger.info("Compactação %s na sessão %s", nivel, sessao.id)
