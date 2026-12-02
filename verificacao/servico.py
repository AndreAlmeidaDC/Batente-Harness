# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de verificação com injeção de feedback de falha. | sha256:27c6c67f
"""Serviço de verificação com injeção de feedback de falha.

Quando um artefato falha na verificação, injeta o feedback como novo
turno de sistema no estado do grafo, com limite de correções.
"""

import logging

from verificacao.models import VerificationResult
from verificacao.verificadores import obter_verificador

logger = logging.getLogger(__name__)

LIMITE_CORRECOES = 3


class ServicoDeVerificacao:
    """Executa verificadores e alimenta o loop de correção."""

    def __init__(self, limite=LIMITE_CORRECOES):
        self.limite = limite

    def verificar(self, sessao, turn, tipo, artefato_ref, artefato):
        """Executa o verificador e registra o resultado."""
        verificador = obter_verificador(tipo)
        if verificador is None:
            logger.warning("Verificador %s não registrado.", tipo)
            return "pass", {}

        status, detalhes = verificador.verificar(artefato)
        ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
        VerificationResult.objects.create(
            session=sessao,
            turn=turn,
            artifact_type=tipo,
            artifact_ref=artefato_ref,
            status=status,
            details=detalhes,
            correction_cycles=ciclos,
        )
        return status, detalhes

    def gerar_feedback(self, tipo, detalhes):
        """Monta o turno de sistema com o feedback de falha."""
        return (
            "A verificação do artefato "
            f"({tipo}) falhou: {detalhes.get('motivo', 'motivo desconhecido')}. "
            "Corrija e entregue novamente."
        )

    def pode_corrigir(self, sessao, tipo):
        """True se ainda há ciclos de correção disponíveis para o tipo."""
        ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
        return ciclos < self.limite

    def registrar_correcao(self, sessao, tipo):
        """Incrementa o contador de correções no estado da sessão."""
        ciclos = sessao.state_data.get("correction_cycles", {})
        ciclos[tipo] = ciclos.get(tipo, 0) + 1
        sessao.state_data["correction_cycles"] = ciclos
        sessao.save(update_fields=["state_data"])
