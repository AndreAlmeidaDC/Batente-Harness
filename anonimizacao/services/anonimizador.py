# TRACE: 008-alta-coesao-baixo-acoplamento | Anonimização de dados pessoais para LGPD. | sha256:8b9508b2
"""Anonimização de dados pessoais para LGPD.

Oferece dois fluxos com **tokenização reversível**:

1. ``AnonimizadorLLM`` — sanitiza texto ANTES de enviar para provedor externo
   (pré-LLM), substituindo dados pessoais por máscaras únicas. O mapeamento
   máscara → valor original é mantido em cache transitório por tenant, para
   que a resposta do LLM possa ser **re-revelada** (máscaras substituídas de
   volta pelos valores originais) antes de ser entregue ao usuário. Assim o
   LLM nunca processa dados pessoais em claro, mas o usuário final recebe a
   resposta legível.

2. ``AnonimizadorLog`` — sanitiza metadados e detalhes de eventos de rastreio
   (pós-fato), usado pela rotina de conformidade diária (``compliance_diario``).

Todos os eventos de anonimização são gravados em ``EventoAnonimizacao`` para
gerar relatório detalhado de conformidade (LGPD Art. 15/26).

Não depende de modelos do Django na camada de detecção: recebe apenas texto e
retorna texto sanitizado. Pode ser chamado de qualquer camada (views,
services, tasks).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Iterable

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .pii_detector import DadoSensível, PIIDetector, detector_padrao
from ..models import EventoAnonimizacao

# Chave de prefixo para o cache do mapeamento reversível por tenant.
# Formato: anonimizacao:map:<tenant_id>
_CACHE_PREFIX = "anonimizacao:map:"
_CACHE_TTL_SEGUNDOS = 3600  # 1 hora de vida do mapeamento (sessão)


@dataclass(frozen=True)
class ResultadoSanitizacao:
    """Resultado de uma sanitização com mapeamento reversível."""

    texto_sanitizado: str
    mapeamentos: list[DadoSensível]
    tenant_id: str
    contexto: str


class AnonimizadorLLM:
    """Sanitiza texto ANTES de enviar para provedor de LLM externo.

    Substitui dados pessoais detectados por máscaras únicas (tokenização).
    O mapeamento máscara → valor original é mantido em cache transitório por
    tenant, permitindo que a resposta do LLM seja **re-revelada** (máscaras
    substituídas de volta pelos valores originais) antes de ser entregue ao
    usuário. Assim o LLM nunca processa dados pessoais em claro, mas o
    usuário final recebe a resposta legível.

    Todos os eventos são gravados em ``EventoAnonimizacao`` para relatório
    de conformidade.
    """

    def __init__(self, detector: PIIDetector | None = None) -> None:
        self.detector = detector or detector_padrao

    # ── Chave de cache por tenant ──────────────────────────────────────

    def _cache_key(self, tenant_id: str) -> str:
        return f"{_CACHE_PREFIX}{tenant_id}"

    def _obter_mapeamentos(self, tenant_id: str) -> dict[str, str]:
        """Retorna dicionário máscara → valor original em cache."""
        return cache.get(self._cache_key(tenant_id), {}) or {}

    def _salvar_mapeamentos(self, tenant_id: str, mapeamentos: dict[str, str]) -> None:
        """Persiste dicionário máscara → valor original em cache."""
        cache.set(self._cache_key(tenant_id), mapeamentos, _CACHE_TTL_SEGUNDOS)

    def _registrar_evento(
        self,
        tenant_id: str,
        dado: DadoSensível,
        contexto: str,
    ) -> None:
        """Grava evento de anonimização no banco para relatório."""
        try:
            valor_hash = hashlib.sha256(dado.valor.encode("utf-8")).hexdigest()[:16]
            EventoAnonimizacao.objects.create(
                tenant_id=tenant_id,
                tipo_dado=dado.tipo,
                mascara_utilizada=dado.mascara,
                valor_original_hash=valor_hash,
                contexto=contexto,
            )
        except Exception:  # pragma: no cover - banco indisponível não deve quebrar LLM
            import logging

            logger = logging.getLogger(__name__)
            logger.debug("Falha ao gravar evento de anonimização", exc_info=True)

    def sanitizar_para_llm(
        self,
        texto: str,
        tenant_id: str,
        contexto: str = "llm_prompt",
    ) -> ResultadoSanitizacao:
        """Substitui dados sensíveis por máscaras únicas e registra mapeamento.

        Cada ocorrência de um dado sensível recebe uma máscara única
        (incluindo um identificador aleatório) para evitar colisões quando o
        mesmo valor aparece múltiplas vezes. O mapeamento é guardado em cache
        por tenant para uso posterior em ``revelar_no_output``.

        Args:
            texto: texto original (prompt, mensagem do usuário, etc.).
            tenant_id: ID do tenant proprietário dos dados.
            contexto: contexto da chamada (ex: ``llm_prompt``, ``llm_resposta``).

        Returns:
            ResultadoSanitizacao com texto sanitizado e lista de mapeamentos.
        """
        if not texto:
            return ResultadoSanitizacao(
                texto_sanitizado=texto,
                mapeamentos=[],
                tenant_id=tenant_id,
                contexto=contexto,
            )

        achados = self.detector.detectar(texto)
        if not achados:
            return ResultadoSanitizacao(
                texto_sanitizado=texto,
                mapeamentos=[],
                tenant_id=tenant_id,
                contexto=contexto,
            )

        # Carrega mapeamentos existentes do cache.
        mapeamentos_existentes = self._obter_mapeamentos(tenant_id)

        resultado = texto
        novos_mapeamentos: list[DadoSensível] = []

        # Substitui da direita para a esquerda para não deslocar índices.
        for achado in reversed(achados):
            # Máscara única com sufixo aleatório para evitar colisão
            # quando o mesmo valor aparece múltiplas vezes.
            sufixo = uuid.uuid4().hex[:4]
            mascara_unica = (
                f"{achado.mascara[:-2]}{sufixo}{achado.mascara[-2:]}"
                if len(achado.mascara) > 2
                else f"{achado.mascara}{sufixo}"
            )

            # Registra no mapeamento transitório (máscara → valor original).
            mapeamentos_existentes[mascara_unica] = achado.valor

            # Evento de auditoria para relatório de conformidade.
            dado_evento = DadoSensível(
                tipo=achado.tipo,
                valor=achado.valor,
                inicio=achado.inicio,
                fim=achado.fim,
                mascara=mascara_unica,
            )
            self._registrar_evento(tenant_id, dado_evento, contexto)
            novos_mapeamentos.append(dado_evento)

            resultado = resultado[: achado.inicio] + mascara_unica + resultado[achado.fim :]

        # Persiste mapeamentos atualizados no cache.
        self._salvar_mapeamentos(tenant_id, mapeamentos_existentes)

        return ResultadoSanitizacao(
            texto_sanitizado=resultado,
            mapeamentos=novos_mapeamentos,
            tenant_id=tenant_id,
            contexto=contexto,
        )

    def sanitizar_mensagens(
        self,
        mensagens: list[dict],
        tenant_id: str,
        contexto: str = "llm_prompt",
    ) -> list[dict]:
        """Sanitiza o conteúdo de uma lista de mensagens (role/content).

        Útil para preparar o payload de chamada LLM sem expor dados pessoais.

        Args:
            mensagens: lista de dicionários com chaves ``role`` e ``content``.
            tenant_id: ID do tenant proprietário dos dados.
            contexto: contexto da chamada.

        Returns:
            Nova lista com conteúdos sanitizados.
        """
        sanitizadas = []
        for msg in mensagens:
            nova = dict(msg)
            if "content" in nova and isinstance(nova["content"], str):
                resultado = self.sanitizar_para_llm(nova["content"], tenant_id, contexto)
                nova["content"] = resultado.texto_sanitizado
            sanitizadas.append(nova)
        return sanitizadas

    def revelar_no_output(
        self,
        texto_resposta: str,
        tenant_id: str,
    ) -> str:
        """Substitui máscaras na resposta do LLM pelos valores originais.

        Usado após receber a resposta do LLM para devolver ao usuário o texto
        legível com os dados pessoais originais, enquanto o LLM processou
        apenas máscaras.

        Args:
            texto_resposta: texto de resposta do LLM (pode conter máscaras).
            tenant_id: ID do tenant proprietário dos dados.

        Returns:
            Texto com máscaras substituídas pelos valores originais.
        """
        if not texto_resposta:
            return texto_resposta

        mapeamentos = self._obter_mapeamentos(tenant_id)
        if not mapeamentos:
            return texto_resposta

        resultado = texto_resposta
        # Substitui máscaras mais longas primeiro para evitar substituição
        # parcial de máscara dentro de outra.
        for mascara in sorted(mapeamentos.keys(), key=len, reverse=True):
            valor_original = mapeamentos[mascara]
            resultado = resultado.replace(mascara, valor_original)

        return resultado

    def limpar_mapeamentos(self, tenant_id: str) -> None:
        """Remove mapeamentos em cache de um tenant (ex: após finalizar sessão)."""
        cache.delete(self._cache_key(tenant_id))

    # ── Relatório de conformidade ──────────────────────────────────────

    @staticmethod
    def gerar_relatorio_eventos(
        tenant_id: str,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        tipo_dado: str | None = None,
    ) -> list[dict]:
        """Gera relatório detalhado de eventos de anonimização (LGPD Art. 15/26).

        Args:
            tenant_id: ID do tenant.
            data_inicio: filtro de data inicial (YYYY-MM-DD).
            data_fim: filtro de data final (YYYY-MM-DD).
            tipo_dado: filtro por tipo (cpf, cnpj, rg, etc.).

        Returns:
            Lista de dicionários com os eventos de anonimização.
        """
        from django.utils import timezone as tz

        queryset = EventoAnonimizacao.objects.filter(tenant_id=tenant_id)

        if data_inicio:
            queryset = queryset.filter(criado_em__date__gte=data_inicio)
        if data_fim:
            queryset = queryset.filter(criado_em__date__lte=data_fim)
        if tipo_dado:
            queryset = queryset.filter(tipo_dado=tipo_dado)

        return [
            {
                "id": str(e.id),
                "tipo_dado": e.tipo_dado,
                "mascara_utilizada": e.mascara_utilizada,
                "valor_original_hash": e.valor_original_hash,
                "contexto": e.contexto,
                "criado_em": e.criado_em.isoformat(),
            }
            for e in queryset.order_by("-criado_em")
        ]


class AnonimizadorLog:
    """Sanitiza detalhes de eventos de rastreio (AgentTraceEvent.detalhe).

    Usado pela rotina de conformidade diária (``compliance_diario``) para
    anonimizar logs antigos antes do prazo de retenção.

    Reutiliza o ``AnonimizadorLLM`` internamente para evitar duplicar a
    lógica de substituição de máscaras.
    """

    def __init__(self, detector: PIIDetector | None = None) -> None:
        self._llm = AnonimizadorLLM(detector)

    def sanitizar_detalhe(
        self,
        detalhe: dict,
        tenant_id: str,
        contexto: str = "log_rastreio",
    ) -> dict:
        """Sanitiza um dicionário de detalhe de evento de rastreio.

        Percorre recursivamente chaves e valores, mascarando qualquer dado
        pessoal encontrado em strings. Cada string sanitizada grava um evento
        no banco para relatório de conformidade.

        Args:
            detalhe: dicionário com metadados do evento.
            tenant_id: ID do tenant.
            contexto: contexto da chamada (ex: ``log_rastreio``).

        Returns:
            Novo dicionário com dados pessoais mascarados.
        """
        return self._sanitizar_valor(detalhe, tenant_id, contexto)

    def _sanitizar_valor(self, valor, tenant_id: str, contexto: str):
        if isinstance(valor, str):
            resultado = self._llm.sanitizar_para_llm(valor, tenant_id, contexto)
            return resultado.texto_sanitizado
        if isinstance(valor, dict):
            return {k: self._sanitizar_valor(v, tenant_id, contexto) for k, v in valor.items()}
        if isinstance(valor, list):
            return [self._sanitizar_valor(v, tenant_id, contexto) for v in valor]
        if isinstance(valor, tuple):
            return tuple(self._sanitizar_valor(v, tenant_id, contexto) for v in valor)
        return valor
