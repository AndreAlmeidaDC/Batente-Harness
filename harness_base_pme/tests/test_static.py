# TRACE: 008-alta-coesao-baixo-acoplamento | Estaticos servidos com DEBUG=False (T172). | sha256:aef3cc1c
"""Estaticos servidos com DEBUG=False (T172).

Gunicorn nao serve arquivos estaticos e o ``staticfiles`` do Django so
serve em DEBUG. A configuracao precisa de ``STATIC_ROOT`` + WhiteNoise no
middleware, e o dev precisa dos finders para nao depender de collectstatic.
"""

from django.conf import settings
from django.test import Client, override_settings

from harness_base_pme.settings import dev as settings_dev


def test_static_root_esta_configurado():
    """Sem STATIC_ROOT o collectstatic nao tem destino."""
    assert settings.STATIC_ROOT
    assert str(settings.STATIC_ROOT).endswith("staticfiles")


def test_whitenoise_esta_no_middleware_e_no_storages():
    """WhiteNoise no meio da cadeia e compressing o que foi coletado."""
    assert "whitenoise.middleware.WhiteNoiseMiddleware" in settings.MIDDLEWARE

    backend = settings.STORAGES["staticfiles"]["BACKEND"]
    assert backend == "whitenoise.storage.CompressedStaticFilesStorage"


def test_dev_usa_finders_para_nao_exigir_collectstatic():
    """Em dev os estaticos sao servidos pelos finders, sem collectstatic."""
    assert settings_dev.WHITENOISE_USE_FINDERS is True


@override_settings(DEBUG=False, WHITENOISE_USE_FINDERS=True)
def test_css_do_projeto_e_servido_com_debug_false():
    """O CSS versionado no repositorio responde 200 sem o servico do runserver."""
    resposta = Client().get("/static/css/base.css")

    assert resposta.status_code == 200
    assert resposta["Content-Type"].startswith("text/css")
