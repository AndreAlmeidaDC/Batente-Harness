# TRACE: 008-alta-coesao-baixo-acoplamento | `BatchLiveStatus` — acumula steps, flush 1x/turno | sha256:a66d6436
"""BatchLiveStatus: Acumula steps em memória, faz flush único por turno.

Reduz DB writes de 12/turno para 1/turno.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from agente_runtime.models import AgentSession
from agente_runtime.grafo.react_loop_helpers import _adicionar_step

logger = logging.getLogger(__name__)


class BatchLiveStatus:
    """Buffer de live_status com flush manual por turno."""

    def __init__(self, sessao_id: str):
        self.sessao_id = sessao_id
        self._live_status = {"phase": "idle", "steps": []}
        self._dirty = False

    def add_step(self, step_type: str, content: str, **kwargs) -> None:
        """Adiciona step ao buffer (não salva no banco)."""
        _adicionar_step(self._live_status, step_type, content, **kwargs)
        self._dirty = True

    def get_live_status(self) -> dict[str, Any]:
        """Retorna live_status atual para leitura (polling AJAX)."""
        return self._live_status

    def flush(self) -> None:
        """Salva live_status no banco (1 write por turno)."""
        if not self._dirty:
            return

        try:
            sessao = AgentSession.objects.get(pk=self.sessao_id)
            state = dict(sessao.state_data or {})
            state["live_status"] = self._live_status
            sessao.state_data = state
            sessao.save(update_fields=["state_data"])
            self._dirty = False
        except Exception:  # noqa: BLE001
            logger.exception("Falha ao flush live_status para sessao %s", self.sessao_id)
            # Não propaga - live_status é apenas observabilidade

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.flush()
        return False
