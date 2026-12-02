# TRACE: 008-alta-coesao-baixo-acoplamento | Validadores LCAG (Logic-Checking and Guardrails) para dreaming. | sha256:b0d21809
# TRACE: 008-alta-coesao-baixo-acoplamento | Validadores LCAG para dreaming. | sha256:pendente
"""Validadores LCAG (Logic-Checking and Guardrails) para dreaming.

Valida propostas de mudanças do dreaming contra transcripts antes de commitar,
garantindo que memórias falsas não sejam persistidas.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)


class SymbolicValidator:
    """Validador simbólico para propostas de dreaming.

    Implementa verificação de consistência contra transcripts e regras de
    negócio para evitar memory poisoning.
    """

    def __init__(self, nome: str = "simbolico"):
        self.nome = nome

    def verify(
        self,
        texto: str,
        metadata: dict,
        kg_snapshot: dict | None = None,
    ) -> ValidationResult:
        """Valida uma proposta de memória contra regras simbólicas.

        Args:
            texto: Texto da proposta de memória.
            metadata: Metadados da nota (tipo, confianca, fonte, etc.).
            kg_snapshot: Snapshot do grafo de conhecimento (opcional).

        Returns:
            ValidationResult com status e motivo.
        """
        motivos_rejeicao = []

        # 1. Verifica comprimento mínimo
        if not texto or len(texto.strip()) < 5:
            motivos_rejeicao.append("texto muito curto ou vazio")

        # 2. Verifica confiança mínima para fatos
        confianca = metadata.get("confianca", 0.5)
        if confianca < 0.3:
            motivos_rejeicao.append(f"confianca muito baixa ({confianca})")

        # 3. Verifica padrões perigosos (injeção, comandos)
        padrões_perigosos = [
            r"(?i)delete\s+",
            r"(?i)rm\s+",
            r"(?i)sudo\s+",
            r"(?i)chmod\s+",
            r"(?i)\bexec\b",
            r"(?i)\beval\b",
        ]
        for padrao in padrões_perigosos:
            if re.search(padrao, texto):
                motivos_rejeicao.append(f"padrão perigoso detectado: {padrao}")

        # 4. Verifica consistência com tipo
        tipo = metadata.get("tipo", "")
        if tipo == "fato" and confianca < 0.5:
            motivos_rejeicao.append("fato com confiança insuficiente")

        status = "REJECTED" if motivos_rejeicao else "APPROVED"
        motivo = "; ".join(motivos_rejeicao) if motivos_rejeicao else "valido"

        return ValidationResult(
            status=status,
            reason=motivo,
            validador=self.nome,
        )

    def verificar_contra_transcript(
        self,
        texto: str,
        transcripts: list[dict],
    ) -> bool:
        """Verifica se a proposta tem suporte nos transcripts.

        Args:
            texto: Texto da proposta.
            transcripts: Lista de transcripts recentes.

        Returns:
            True se há suporte suficiente, False caso contrário.
        """
        if not transcripts:
            return True  # Sem transcripts, não pode rejeitar por falta de evidência

        palavras_chave = set(
            palavra.lower() for palavra in re.findall(r"\w{4,}", texto) if len(palavra) >= 4
        )

        if not palavras_chave:
            return True

        texto_transcrito = " ".join(t.get("texto", "") for t in transcripts).lower()

        palavras_encontradas = sum(1 for palavra in palavras_chave if palavra in texto_transcrito)

        # Requer pelo menos 50% das palavras-chave encontradas nos transcripts
        return palavras_encontradas >= max(1, len(palavras_chave) * 0.5)


class ValidationResult:
    """Resultado de validação de uma proposta de memória."""

    def __init__(
        self,
        status: str,
        reason: str,
        validador: str = "desconhecido",
    ):
        self.status = status  # "APPROVED" ou "REJECTED"
        self.reason = reason
        self.validador = validador

    @property
    def status_value(self) -> str:
        return self.status

    @property
    def reason_value(self) -> str:
        return self.reason
