# TRACE: 008-alta-coesao-baixo-acoplamento | Serviços de governança, retenção e DSAR da memória agêntica. | sha256:633166fe
"""Serviços de governança, retenção e DSAR da memória agêntica.

Opera sobre o espelho Django (``MemoriaNota``) e, quando um adapter é
fornecido, propaga exclusão para o EpochDB. A remoção no espelho Django é
a garantia de governança; a remoção no EpochDB é best-effort com log.
"""

from __future__ import annotations

import logging
from typing import Any

from memoria_agentica.models import MemoriaGovernancaEvento, MemoriaNota

logger = logging.getLogger(__name__)


class ServicoGovernancaMemoria:
    """Operações de governança de memória por tenant/usuário/sessão."""

    def __init__(self, adapter: Any | None = None):
        self.adapter = adapter
        self.ultima_evidencia: dict[str, Any] = {}

    def listar_para_dsar(self, *, tenant_id: str, usuario_id: str) -> list[MemoriaNota]:
        """Lista notas de memória do titular para atendimento de DSAR."""
        return list(
            MemoriaNota.objects.filter(tenant_id=tenant_id, usuario_id=usuario_id).order_by(
                "-criado_em"
            )
        )

    def _purgar_epochdb(self, notas: list[MemoriaNota], *, hard: bool = False) -> int:
        """Remove notas correspondentes no EpochDB (best-effort)."""
        if self.adapter is None:
            return 0
        removidos = 0
        for nota in notas:
            memory_id = getattr(nota, "epochdb_id", None)
            if not memory_id:
                continue
            try:
                esquecer = getattr(self.adapter, "esquecer", None)
                if callable(esquecer):
                    esquecer(memory_id, hard=hard)
                    removidos += 1
            except Exception:
                logger.warning(
                    "Falha ao purgar memória no EpochDB",
                    extra={"tenant_id": str(nota.tenant_id), "memory_id": str(memory_id)},
                    exc_info=True,
                )
        return removidos

    def _registrar_evento(self, **dados: Any) -> None:
        """Persiste recibo de governança para auditoria ponta a ponta."""
        try:
            MemoriaGovernancaEvento.objects.create(
                tenant_id=str(dados.get("tenant_id")),
                acao=str(dados.get("acao", "")),
                escopo=str(dados.get("escopo", "")),
                alvo_id=str(dados.get("alvo_id", "")),
                django_removidos=int(dados.get("django_removidos", 0)),
                epochdb_removidos=int(dados.get("epochdb_removidos", 0)),
                hard=bool(dados.get("hard", False)),
                detalhes={
                    k: v
                    for k, v in dados.items()
                    if k
                    not in {
                        "acao",
                        "tenant_id",
                        "escopo",
                        "alvo_id",
                        "django_removidos",
                        "epochdb_removidos",
                        "hard",
                    }
                },
            )
        except Exception:
            logger.warning("Falha ao persistir recibo de governança", exc_info=True)

    def purgar_por_usuario(self, *, tenant_id: str, usuario_id: str, hard: bool = False) -> int:
        """Remove notas do usuário no tenant, preservando outros escopos."""
        qs = MemoriaNota.objects.filter(tenant_id=tenant_id, usuario_id=usuario_id)
        notas = list(qs.only("id", "tenant_id", "epochdb_id"))
        epochdb_removidos = self._purgar_epochdb(notas, hard=hard)
        qtd, _ = qs.delete()
        self.ultima_evidencia = {
            "acao": "purgar_por_usuario",
            "tenant_id": str(tenant_id),
            "usuario_id": str(usuario_id),
            "escopo": "usuario",
            "alvo_id": str(usuario_id),
            "django_removidos": int(qtd),
            "epochdb_removidos": int(epochdb_removidos),
            "hard": bool(hard),
        }
        self._registrar_evento(**self.ultima_evidencia)
        logger.info("Memória purgada por usuário", extra=self.ultima_evidencia)
        return int(qtd)

    def purgar_por_tenant(self, *, tenant_id: str, hard: bool = False) -> int:
        """Remove todas as notas do tenant (uso administrativo/compliance)."""
        qs = MemoriaNota.objects.filter(tenant_id=tenant_id)
        notas = list(qs.only("id", "tenant_id", "epochdb_id"))
        epochdb_removidos = self._purgar_epochdb(notas, hard=hard)
        qtd, _ = qs.delete()
        self.ultima_evidencia = {
            "acao": "purgar_por_tenant",
            "tenant_id": str(tenant_id),
            "escopo": "tenant",
            "alvo_id": str(tenant_id),
            "django_removidos": int(qtd),
            "epochdb_removidos": int(epochdb_removidos),
            "hard": bool(hard),
        }
        self._registrar_evento(**self.ultima_evidencia)
        logger.info("Memória purgada por tenant", extra=self.ultima_evidencia)
        return int(qtd)

    def purgar_por_sessao(self, *, tenant_id: str, sessao_id: str, hard: bool = False) -> int:
        """Remove notas de memória originadas na sessão dentro do tenant."""
        qs = MemoriaNota.objects.filter(tenant_id=tenant_id, sessao_origem_id=sessao_id)
        notas = list(qs.only("id", "tenant_id", "epochdb_id"))
        epochdb_removidos = self._purgar_epochdb(notas, hard=hard)
        qtd, _ = qs.delete()
        self.ultima_evidencia = {
            "acao": "purgar_por_sessao",
            "tenant_id": str(tenant_id),
            "sessao_id": str(sessao_id),
            "escopo": "sessao",
            "alvo_id": str(sessao_id),
            "django_removidos": int(qtd),
            "epochdb_removidos": int(epochdb_removidos),
            "hard": bool(hard),
        }
        self._registrar_evento(**self.ultima_evidencia)
        logger.info("Memória purgada por sessão", extra=self.ultima_evidencia)
        return int(qtd)

    def expirar_notas(self, *, tenant_id: str, usuario_id: str | None = None) -> int:
        """Marca notas como expiradas sem remoção física imediata."""
        qs = MemoriaNota.objects.filter(tenant_id=tenant_id, expirada=False)
        if usuario_id:
            qs = qs.filter(usuario_id=usuario_id)
        return int(qs.update(expirada=True))

    def resumo_escopo(self, *, tenant_id: str) -> dict[str, Any]:
        """Retorna resumo operacional do escopo de memória do tenant."""
        qs = MemoriaNota.objects.filter(tenant_id=tenant_id)
        return {
            "tenant_id": tenant_id,
            "total": qs.count(),
            "expiradas": qs.filter(expirada=True).count(),
            "ativas": qs.filter(expirada=False).count(),
        }
