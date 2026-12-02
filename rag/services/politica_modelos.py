# TRACE: 008-alta-coesao-baixo-acoplamento | Política corporativa fail-closed de processamento externo do RAG (RF-11/RN-02). | sha256:35a6e07a
"""Política corporativa fail-closed de processamento externo do RAG (RF-11/RN-02).

Decide, **antes de qualquer envio**, se o app pode processar conteúdo com um
provedor externo (Gemini é a única opção desta feature) — para embeddings e
para extração de grafo. A fonte autoritativa é
``rag.models.PoliticaProcessamentoExterno``: registro próprio do app, sem
FK de tenant, que fecha a lacuna L-04.

Regras (fail-closed, precedência RN-02):

1. Modelo **local** → sempre permitido (não é processamento externo).
2. Sem registro de política → **negado** (``sem_politica``).
3. ``habilitado=False`` → **negado** (``politica_negada``), mesmo com o
   tenant configurando provedor externo e chave.
4. Provedor fora da lista autorizada → **negado** (``provedor_nao_autorizado``).

A negativa é levantada **antes** de resolver segredo, tocar o vault ou
qualquer provedor: nenhuma chamada de rede acontece. Toda decisão de
provedor externo vira ``SecurityEvent`` imutável sem conteúdo nem segredo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from rag.config import fingerprint_indice
from rag.erros import ModeloSemSegredo, ProcessamentoExternoNegado
from rag.models import PoliticaProcessamentoExterno, TenantRagConfig

if TYPE_CHECKING:
    from multi_tenant.models import Tenant

logger = logging.getLogger(__name__)

EVENTO_NEGADO = "processamento_externo_negado"
EVENTO_AUTORIZADO = "processamento_externo_autorizado"

#: Linguagem de governança ("gemini") → slug de provedor usado pelo app.
_SINONIMOS = {"gemini": "google"}


def _normalizar(slug: str) -> str:
    """Normaliza um slug de provedor para comparação (``gemini``≡``google``)."""
    chave = slug.strip().lower()
    return _SINONIMOS.get(chave, chave)


def politica_vigente() -> PoliticaProcessamentoExterno | None:
    """Política corporativa vigente (a mais recente); ``None`` = negar."""
    return PoliticaProcessamentoExterno.objects.order_by("-atualizado_em").first()


@dataclass(frozen=True)
class DecisaoProcessamento:
    """Resultado imutável da política para um envio ao provedor."""

    tenant_id: Any
    modelo: str
    provedor_externo: str | None
    fingerprint: str
    permitido: bool
    motivo: str

    @property
    def externo(self) -> bool:
        """``True`` quando o envio alcançaria um provedor externo."""
        return self.provedor_externo is not None

    def exigir_permitido(self) -> None:
        """Levanta ``ProcessamentoExternoNegado`` quando a política nega.

        Raises:
            ProcessamentoExternoNegado: sem conteúdo nem segredo na mensagem.
        """
        if not self.permitido:
            raise ProcessamentoExternoNegado(
                provedor=self.provedor_externo or "desconhecido",
                modelo=self.modelo,
                motivo=self.motivo,
            )


def decidir_envio(
    tenant: Tenant | None,
    *,
    modelo: str,
    provedor_externo: str | None,
    dimensao: int | None = None,
) -> DecisaoProcessamento:
    """Resolve a política corporativa para um envio de conteúdo.

    Args:
        tenant: dono do conteúdo (informativo para auditoria).
        modelo: modelo de embeddings configurado.
        provedor_externo: slug do provedor externo ou ``None`` para modelo local.
        dimensao: dimensão do índice vetorial, parte da identidade
            (fingerprint). Ausente na extração de grafo, que não tem
            índice — aí a decisão sai sem fingerprint.

    Returns:
        Decisão imutável com fingerprint do índice, permissão e motivo.
    """
    base = DecisaoProcessamento(
        tenant_id=getattr(tenant, "id", tenant),
        modelo=modelo,
        provedor_externo=provedor_externo,
        fingerprint=fingerprint_indice(modelo, dimensao) if dimensao is not None else "",
        permitido=False,
        motivo="modelo_local",
    )
    if provedor_externo is None:
        return replace(base, permitido=True)

    politica = politica_vigente()
    if politica is None:
        return replace(base, motivo="sem_politica")
    if not politica.habilitado:
        return replace(base, motivo="politica_negada")
    autorizados = {_normalizar(provedor) for provedor in politica.provedores_lista}
    if _normalizar(provedor_externo) not in autorizados:
        return replace(base, motivo="provedor_nao_autorizado")
    return replace(base, permitido=True, motivo="politica_autorizada")


def registrar_decisao(decisao: DecisaoProcessamento, *, operacao: str = "embed") -> None:
    """Audita a decisão de processamento externo (best-effort, sem segredo).

    Só provedores externos geram evento: modelo local é o caminho padrão e
    registrar cada embedding de rotina só poluiria a trilha. Nenhuma
    mensagem de conteúdo ou chave entra no evento — apenas tenant, provedor,
    modelo e o código do motivo.

    Args:
        decisao: decisão a registrar.
        operacao: rótulo da operação (``embed`` ou ``extracao``), que vira
            o prefixo do ``action`` do evento.
    """
    if not decisao.externo:
        return
    from permissoes.models import SecurityEvent

    event_type = EVENTO_AUTORIZADO if decisao.permitido else EVENTO_NEGADO
    acao = (
        f"{operacao} tenant={decisao.tenant_id or '-'} "
        f"provedor={decisao.provedor_externo} modelo={decisao.modelo}"
    )
    try:
        SecurityEvent.objects.create(event_type=event_type, action=acao, reason=decisao.motivo)
    except Exception:  # noqa: BLE001 - auditoria nunca derruba a operação
        logger.exception("Falha ao gravar SecurityEvent de política | motivo=%s", decisao.motivo)
    logger.info(
        "politica processamento externo | permitido=%s motivo=%s provedor=%s modelo=%s tenant=%s",
        decisao.permitido,
        decisao.motivo,
        decisao.provedor_externo,
        decisao.modelo,
        decisao.tenant_id,
    )


def segredo_do_provedor(
    tenant: Tenant | None,
    *,
    provedor: str = "",
    vault: Any = None,
) -> str:
    """Resolve o segredo do provedor externo no lado do app (vault > config).

    Precedência: referência de vault (``TenantRagConfig.embedding_vault_ref``)
    consultando o adaptador, senão a chave guardada na configuração do tenant.
    O segredo nunca vem do request, de env do serviço EpochDB nem de log.

    Args:
        tenant: dono da configuração.
        provedor: slug usado na mensagem de erro (quando conhecido).
        vault: adaptador de vault; quando ``None`` e há referência, usa o
            adaptador padrão (``billing_byok.services.vault``).

    Returns:
        O segredo (nunca vazio).

    Raises:
        ModeloSemSegredo: sem referência nem chave configuradas.
    """
    cfg = TenantRagConfig.objects.filter(tenant=tenant).first() if tenant is not None else None
    referencia = (cfg.embedding_vault_ref if cfg else "").strip()
    if referencia:
        adaptador = vault if vault is not None else _vault_padrao()
        segredo = adaptador.get_secret(referencia)
        if segredo:
            return str(segredo)
    chave = (cfg.embedding_api_key if cfg else "").strip()
    if not chave:
        raise ModeloSemSegredo(provedor or "desconhecido")
    return chave


def _vault_padrao():
    """Adaptador de vault do app (injeção de dependência por default)."""
    from billing_byok.services.vault import obter_adaptador_vault

    return obter_adaptador_vault()
