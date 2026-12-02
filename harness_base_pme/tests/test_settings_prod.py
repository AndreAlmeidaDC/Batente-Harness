# TRACE: 008-alta-coesao-baixo-acoplamento | Guard de configuração de produção (T175). | sha256:6a9c876e
"""Guard de configuração de produção (T175).

``prod.py`` precisa recusar chave fraca, hosts curinga/vazios, SQLite e
senha trivial — o servidor não pode abrir com a configuração de exemplo.
"""

import pytest
from django.core.exceptions import ImproperlyConfigured

from harness_base_pme.settings._producao import CHAVE_MINIMA, checar_producao

CHAVE_BOA = "k" * (CHAVE_MINIMA + 10)


def _postgres(**overrides) -> dict:
    """Conexão PostgreSQL plausível para os testes."""
    base = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "harness_base_pme",
        "USER": "harness",
        "PASSWORD": "senha-forte-xyz",
        "HOST": "postgres",
        "PORT": 5432,
    }
    base.update(overrides)
    return base


def _checar(**overrides) -> None:
    """Chama o guard com uma configuração saudável, aplicando as deviations."""
    kwargs = {
        "secret_key": CHAVE_BOA,
        "allowed_hosts": ["app.exemplo.com.br"],
        "databases": _postgres(),
        "debug_ambiente": False,
        "sandbox_provider": "e2b",
    }
    kwargs.update(overrides)
    checar_producao(**kwargs)


def test_configuracao_saudavel_passa():
    """Configuração real de produção abre sem erro."""
    _checar()


@pytest.mark.parametrize(
    "secret_key",
    [
        "troque-por-uma-chave-secreta-forte",
        "curta",
        "",
    ],
    ids=["exemplo-do-repo", "curta", "vazia"],
)
def test_recusa_secret_key_fraca(secret_key):
    """Placeholder do repo, chave curta ou vazia derrubam o startup."""
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY insegura"):
        _checar(secret_key=secret_key)


@pytest.mark.parametrize(
    "hosts",
    [[], None, ["*"], ["*.exemplo.com"]],
    ids=["vazia", "nulo", "coringa", "coringa-suffix"],
)
def test_recusa_hosts_inseguros(hosts):
    """ALLOWED_HOSTS vazio ou com curinga é recusado."""
    with pytest.raises(ImproperlyConfigured, match="ALLOWED_HOSTS"):
        _checar(allowed_hosts=hosts)


def test_recusa_sqlite_em_producao():
    """SQLite (fallback do base) não pode ser o banco de produção."""
    with pytest.raises(ImproperlyConfigured, match="SQLite"):
        _checar(databases={"ENGINE": "django.db.backends.sqlite3", "NAME": "/app/db.sqlite3"})


def test_recusa_senha_de_banco_trivial():
    """A senha de exemplo do Compose é recusada."""
    with pytest.raises(ImproperlyConfigured, match="trivial"):
        _checar(databases=_postgres(PASSWORD="harness"))


def test_recusa_banco_sem_senha_e_sem_host():
    """Banco sem senha e sem host são recusados."""
    with pytest.raises(ImproperlyConfigured) as erro:
        _checar(databases=_postgres(PASSWORD="", HOST=""))

    mensagem = str(erro.value)
    assert "sem senha" in mensagem
    assert "sem HOST" in mensagem


def test_recusa_debug_true_no_ambiente():
    """DEBUG=True no ambiente de produção é sinal de configuração errada."""
    with pytest.raises(ImproperlyConfigured, match="DEBUG=True"):
        _checar(debug_ambiente=True)


def test_relata_todos_os_problemas_de_once():
    """Todos os problemas aparecem na mesma exceção (uma ida ao log, um deploy parado)."""
    with pytest.raises(ImproperlyConfigured) as erro:
        _checar(
            secret_key="curta",
            allowed_hosts=["*"],
            databases={"ENGINE": "django.db.backends.sqlite3", "NAME": "/app/db.sqlite3"},
            debug_ambiente=True,
        )

    mensagem = str(erro.value)
    for trecho in ("DEBUG=True", "SECRET_KEY insegura", "ALLOWED_HOSTS", "SQLite"):
        assert trecho in mensagem


def test_hardening_de_http_esta_ligado():
    """TLS, HSTS e bloqueio de frame fazem parte do perfil de produção."""
    from harness_base_pme.settings import _producao

    assert _producao.SECURE_SSL_REDIRECT is True
    assert _producao.SESSION_COOKIE_SECURE is True
    assert _producao.CSRF_COOKIE_SECURE is True
    assert _producao.SECURE_HSTS_SECONDS > 0
    assert _producao.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
    assert _producao.SECURE_CONTENT_TYPE_NOSNIFF is True
    assert _producao.X_FRAME_OPTIONS == "DENY"
    assert _producao.SECURE_REDIRECT_EXEMPT == [r"^health/$"]


# ── Item 25: CSP, sandbox e check --deploy ────────────────────────────────


def test_recusa_sandbox_docker_em_producao():
    """SANDBOX_PROVIDER=docker fora de DEBUG derruba o boot de produção."""
    with pytest.raises(ImproperlyConfigured, match="SANDBOX_PROVIDER=docker"):
        _checar(sandbox_provider="docker")


def test_csp_definida_no_perfil_de_producao():
    """O perfil de produção declara uma CSP com frame-ancestors e origens do template."""
    from harness_base_pme.settings import _producao

    csp = _producao.CSP
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "https://cdn.tailwindcss.com" in csp  # CDN carregado pelo base.html
    assert "https://unpkg.com" in csp  # htmx


def test_middleware_csp_envia_header():
    """Com settings.CSP definida, a resposta sai com o header."""
    from django.http import HttpResponse
    from django.test import RequestFactory, override_settings

    from harness_base_pme.middleware import CabecalhoCSPMiddleware

    def get_response(_request):
        return HttpResponse("ok")

    with override_settings(CSP="default-src 'self'"):
        middleware = CabecalhoCSPMiddleware(get_response)
        resposta = middleware(RequestFactory().get("/"))

    assert resposta.headers["Content-Security-Policy"] == "default-src 'self'"


def test_middleware_csp_desligada_sem_setting():
    """Sem settings.CSP (dev/teste) o middleware se desliga no boot."""
    from django.core.exceptions import MiddlewareNotUsed
    from django.test import override_settings

    from harness_base_pme.middleware import CabecalhoCSPMiddleware

    with override_settings(CSP=None):
        with pytest.raises(MiddlewareNotUsed):
            CabecalhoCSPMiddleware(lambda _r: None)


# ── Perfil de transporte (TLS x HTTP local) ──────────────────────────────


def test_perfil_http_com_tls_mantem_hardening():
    """Com proxy TLS, cookies/HSTS/CSP ficam no modo seguro."""
    from harness_base_pme.settings._producao import perfil_http

    perfil = perfil_http(True)

    assert perfil.redirecionar_https is True
    assert perfil.cookie_seguro is True
    assert perfil.hsts_segundos > 0
    assert perfil.hsts_inclui_subdominios is True
    assert "upgrade-insecure-requests" in perfil.csp


def test_perfil_http_sem_tls_nao_quebra_o_localhost():
    """HTTP puro: sem cookie `Secure`, sem HSTS e sem upgrade de estáticos.

    Este é o modo do Compose local (`http://localhost:8000`). Cookie `Secure`
    seria descartado pelo navegador (login não persiste) e o
    `upgrade-insecure-requests` reescreveria `/static/...` para https.
    """
    from harness_base_pme.settings._producao import perfil_http

    perfil = perfil_http(False)

    assert perfil.redirecionar_https is False
    assert perfil.cookie_seguro is False
    assert perfil.hsts_segundos == 0
    assert perfil.hsts_inclui_subdominios is False
    assert perfil.hsts_preload is False
    assert "upgrade-insecure-requests" not in perfil.csp
    # O resto da CSP continua valendo no modo HTTP.
    assert "default-src 'self'" in perfil.csp
    assert "frame-ancestors 'none'" in perfil.csp
    assert not perfil.csp.endswith(";")
