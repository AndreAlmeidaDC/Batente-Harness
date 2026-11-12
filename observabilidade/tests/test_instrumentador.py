# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de observabilidade: instrumentador | sha256:89de8eb1
from __future__ import annotations
from unittest.mock import MagicMock, patch
from django.test import TestCase, override_settings


class TesteInstrumentador(TestCase):
    @override_settings(OTEL_HABILITADO=False)
    def testa_desabilitado(self):
        import observabilidade.instrumentador as mod

        mod._instrumentado = False
        with patch("observabilidade.instrumentador._instrumentar_langchain") as mock_lc:
            mod.instrumentar()
            mock_lc.assert_not_called()

    @override_settings(OTEL_HABILITADO=True)
    def testa_idempotente(self):
        import observabilidade.instrumentador as mod

        mod._instrumentado = True
        with patch("observabilidade.instrumentador._instrumentar_langchain") as mock_lc:
            mod.instrumentar()
            mock_lc.assert_not_called()

    @override_settings(OTEL_HABILITADO=True)
    def testa_instrumenta_beeai(self):
        mock_instancia = MagicMock()
        mock_cls = MagicMock(return_value=mock_instancia)
        with patch.dict(
            "sys.modules",
            {"openinference.instrumentation.beeai": MagicMock(BeeAIInstrumentor=mock_cls)},
        ):
            from observabilidade.instrumentador import _instrumentar_langchain

            _instrumentar_langchain()
            mock_instancia.instrument.assert_called_once()

    @override_settings(OTEL_HABILITADO=True)
    def testa_fallback_sem_beeai(self):
        import importlib

        with patch.dict(
            "sys.modules",
            {
                "openinference": None,
                "openinference.instrumentation": None,
                "openinference.instrumentation.beeai": None,
            },
        ):
            from observabilidade import instrumentador as mod

            # Should not raise
            mod._instrumentar_langchain()

    def testa_obter_tracer(self):
        from observabilidade.instrumentador import obter_tracer

        tracer = obter_tracer()
        self.assertTrue(tracer is None or hasattr(tracer, "start_as_current_span"))
