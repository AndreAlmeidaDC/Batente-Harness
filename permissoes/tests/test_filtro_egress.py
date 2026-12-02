# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T134: filtro de egress anti-SSRF (REST, MCP, A2A, web). | sha256:5c380296
"""Testes da T134: filtro de egress anti-SSRF (REST, MCP, A2A, web).

Cobre: esquema, host, credenciais, hostnames de metadata, literais
loopback/privados/link-local, resolução DNS injetável (fail-closed),
allowlist de domínios e o transporte ``requisicao_egress`` com
revalidação de cada redirecionamento.
"""

import socket
from unittest.mock import MagicMock

import pytest

from permissoes.filtro_saida import SaidaBloqueada, requisicao_egress, validar_egress
from permissoes.models import SecurityEvent


def _resolver(*ips):
    """Resolver fake que devolve os IPs informados."""
    return lambda _host: list(ips)


def _resolver_falha(_host):
    raise socket.gaierror(-2, "Name or service not known")


def _resolver_proibido(_host):
    pytest.fail("nao deveria resolver DNS neste caminho")


def _resp(status, location=None):
    resp = MagicMock()
    resp.status_code = status
    resp.headers = {"location": location} if location else {}
    return resp


# -- esquema / host / credenciais --------------------------------------------


@pytest.mark.parametrize(
    "url",
    ["ftp://example.com/a", "file:///etc/passwd", "gopher://x", "javascript:alert(1)"],
)
def test_bloqueia_esquema_nao_http(db, url):
    with pytest.raises(SaidaBloqueada, match="esquema"):
        validar_egress(url)


def test_bloqueia_url_sem_host(db):
    with pytest.raises(SaidaBloqueada, match="sem host"):
        validar_egress("http://")


def test_bloqueia_credenciais_na_url(db):
    with pytest.raises(SaidaBloqueada, match="credenciais"):
        validar_egress("https://user:senha@example.com/", resolver=_resolver("93.184.216.34"))


def test_bloqueia_url_invalida(db):
    with pytest.raises(SaidaBloqueada, match="URL invalida"):
        validar_egress("http://[::1")


# -- hostnames de metadata (sempre, antes do DNS) ----------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://metadata.google.internal./",
        "http://instance-data/",
    ],
)
def test_bloqueia_hostnames_de_metadata(db, url):
    with pytest.raises(SaidaBloqueada, match="metadata"):
        validar_egress(url, resolver=_resolver_proibido)


def test_metadata_bloqueia_mesmo_com_rede_local(db):
    with pytest.raises(SaidaBloqueada, match="metadata"):
        validar_egress(
            "http://metadata.google.internal/computeMetadata/v1/", permitir_rede_local=True
        )


# -- loopback / privados: modo estrito vs. rede local (A2A) ------------------


def test_localhost_bloqueado_no_modo_estrito_sem_dns(db):
    with pytest.raises(SaidaBloqueada, match="loopback"):
        validar_egress("http://localhost:8080/", resolver=_resolver_proibido)


def test_localhost_permitido_com_rede_local(db):
    url = "http://localhost:9999/a2a"
    assert validar_egress(url, permitir_rede_local=True, resolver=_resolver("127.0.0.1")) == url


@pytest.mark.parametrize(
    "url, fragmento",
    [
        ("http://127.0.0.1:9000/", "loopback"),
        ("http://10.0.0.5/api", "interno"),
        ("http://192.168.1.1/", "interno"),
        ("http://[::1]/", "loopback"),
        ("http://[fd00::1]/", "interno"),
    ],
)
def test_bloqueia_internos_no_modo_estrito(db, url, fragmento):
    with pytest.raises(SaidaBloqueada, match=fragmento):
        validar_egress(url)


@pytest.mark.parametrize("url", ["http://10.0.0.5/api", "http://[fd00::1]/"])
def test_permite_internos_com_rede_local(db, url):
    assert validar_egress(url, permitir_rede_local=True) == url


@pytest.mark.parametrize(
    "url, fragmento",
    [
        ("http://169.254.169.254/latest/meta-data/", "link-local"),
        ("http://0.0.0.0/", "nao especificado"),
        ("http://[fe80::1]/", "link-local"),
    ],
)
def test_bloqueia_sempre_mesmo_com_rede_local(db, url, fragmento):
    with pytest.raises(SaidaBloqueada, match=fragmento):
        validar_egress(url)
    with pytest.raises(SaidaBloqueada, match=fragmento):
        validar_egress(url, permitir_rede_local=True)


def test_permite_ip_publico(db):
    url = "http://93.184.216.34/doc"
    assert validar_egress(url) == url


# -- DNS injetado (fail-closed) ----------------------------------------------


def test_hostname_resolvendo_para_privado_bloqueia(db):
    with pytest.raises(SaidaBloqueada, match="interno"):
        validar_egress("http://api.interna.teste/", resolver=_resolver("10.1.2.3"))


def test_hostname_resolvendo_para_publico_permite(db):
    url = "https://api.exemplo.com/v1"
    assert validar_egress(url, resolver=_resolver("93.184.216.34")) == url


def test_qualquer_ip_privado_bloqueia_mesmo_com_publico(db):
    with pytest.raises(SaidaBloqueada, match="interno"):
        validar_egress(
            "https://api.exemplo.com/v1",
            resolver=_resolver("93.184.216.34", "10.0.0.1"),
        )


def test_falha_de_dns_bloqueia(db):
    with pytest.raises(SaidaBloqueada, match="nao resolveu"):
        validar_egress("https://nao-existe.teste/", resolver=_resolver_falha)


def test_dns_sem_ips_bloqueia(db):
    with pytest.raises(SaidaBloqueada, match="sem IP resolvido"):
        validar_egress("https://vazio.teste/", resolver=_resolver())


def test_ip_invalido_do_resolver_bloqueia(db):
    with pytest.raises(SaidaBloqueada, match="IP invalido"):
        validar_egress("https://bugado.teste/", resolver=_resolver("not-an-ip"))


# -- allowlist de domínios (web) ----------------------------------------------


def test_exigir_dominio_permite_dominio_da_allowlist(db):
    url = "https://api.openai.com/v1/models"
    assert validar_egress(url, exigir_dominio=True, resolver=_resolver("93.184.216.34")) == url


def test_exigir_dominio_bloqueia_fora_da_allowlist(db):
    with pytest.raises(SaidaBloqueada, match="allowlist"):
        validar_egress(
            "https://evil.example.com/x", exigir_dominio=True, resolver=_resolver("93.184.216.34")
        )


def test_negacao_gera_security_event(db):
    with pytest.raises(SaidaBloqueada):
        validar_egress("http://169.254.169.254/")
    evento = SecurityEvent.objects.get(event_type="egress_negado")
    assert "169.254.169.254" in evento.action
    assert evento.severity == "HIGH"


# -- transporte com revalidação de redirects ---------------------------------


def test_redirect_para_metadata_e_bloqueado_na_2a_via(monkeypatch, db):
    chamadas = []

    def fake_request(metodo, url, **kwargs):
        chamadas.append((metodo, url))
        return _resp(302, location="http://169.254.169.254/latest/meta-data/")

    monkeypatch.setattr("permissoes.filtro_saida.httpx.request", fake_request)
    with pytest.raises(SaidaBloqueada, match="link-local"):
        requisicao_egress("GET", "http://93.184.216.34/inicio")
    assert len(chamadas) == 1


def test_redirect_loop_excede_o_maximo(monkeypatch, db):
    chamadas = []

    def fake_request(metodo, url, **kwargs):
        chamadas.append(url)
        return _resp(302, location="http://93.184.216.34/hop")

    monkeypatch.setattr("permissoes.filtro_saida.httpx.request", fake_request)
    with pytest.raises(SaidaBloqueada, match="redirecionamentos"):
        requisicao_egress("GET", "http://93.184.216.34/inicio", max_redirecionamentos=3)
    assert len(chamadas) == 4


def test_retorna_resposta_final_e_ignora_follow_redirects(monkeypatch, db):
    capturado = {}

    def fake_request(metodo, url, **kwargs):
        capturado.update(kwargs)
        return _resp(200)

    monkeypatch.setattr("permissoes.filtro_saida.httpx.request", fake_request)
    resp = requisicao_egress("GET", "http://93.184.216.34/a", follow_redirects=True, timeout=5)
    assert resp.status_code == 200
    assert "follow_redirects" not in capturado
    assert capturado["timeout"] == 5


def test_post_vira_get_apos_redirect_303(monkeypatch, db):
    chamadas = []
    iteracoes = iter(
        [
            _resp(303, location="http://93.184.216.34/b"),
            _resp(200),
        ]
    )

    def fake_request(metodo, url, **kwargs):
        chamadas.append((metodo, kwargs))
        return next(iteracoes)

    monkeypatch.setattr("permissoes.filtro_saida.httpx.request", fake_request)
    resp = requisicao_egress("POST", "http://93.184.216.34/a", json={"x": 1})
    assert resp.status_code == 200
    assert chamadas[0][0] == "POST"
    assert chamadas[1][0] == "GET"
    assert "json" not in chamadas[1][1]


def test_redirect_sem_location_retorna_a_propria_resposta(monkeypatch, db):
    monkeypatch.setattr("permissoes.filtro_saida.httpx.request", lambda m, u, **kw: _resp(301))
    resp = requisicao_egress("GET", "http://93.184.216.34/a")
    assert resp.status_code == 301
