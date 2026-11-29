# TRACE: 008-alta-coesao-baixo-acoplamento | Robustez da injeção de memória: um metadado ruim não derruba o contexto. | sha256:88e6df2a
# TRACE: 008-alta-coesao-baixo-acoplamento | Robustez da injeção de memória contra metadados malformados. | sha256:pendente
"""Robustez da injeção de memória: um metadado ruim não derruba o contexto."""

from __future__ import annotations

from unittest.mock import patch

import pytest


class _MemoriaFake:
    def __init__(self, text: str, metadata: dict):
        self.text = text
        self.metadata = metadata


@pytest.mark.django_db
def test_confianca_malformada_nao_derruba_injecao():
    """Confiança não numérica usa o padrão e os demais itens continuam entrando."""
    from memoria_agentica.services.fachada import MemoriaService
    from multi_tenant.models import Tenant

    tenant = Tenant.objects.create(name="Memória Robusta", active_plan_status="ACTIVE")

    with (
        patch.object(MemoriaService, "_verificar_politica_ia", return_value=True),
        patch("memoria_agentica.services.fachada.EpochAdapter") as mock_epoch,
        patch(
            "memoria_agentica.services.legado_episodico.carregar_memorias_legadas",
            return_value=[],
        ),
    ):
        mock_epoch.return_value.search.return_value = [
            _MemoriaFake("memoria valida", {"confianca": 0.9}),
            _MemoriaFake("memoria com confianca invalida", {"confianca": "alta"}),
        ]
        mock_epoch.return_value.get_hot_summary_snapshot.return_value = ""

        servico = MemoriaService(contexto={"tenant_id": str(tenant.id), "sessao_id": "sessao-1"})
        resultado = servico.injetar_contexto()

    assert "memoria valida" in resultado
    assert "memoria com confianca invalida" in resultado
