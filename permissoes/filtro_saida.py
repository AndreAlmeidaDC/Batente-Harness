# TRACE: 008-alta-coesao-baixo-acoplamento | Filtro de saída (egress) da sandbox e das integrações (T134). | sha256:a4ef5a9d
"""Filtro de saída (egress) da sandbox e das integrações (T134).

Três camadas num único módulo (um registry por conceito):

1. **Allowlist de domínios** (``FiltroDeSaida``) — usada por web/sandbox;
2. **Bloqueio de endereços internos/metadata** (``validar_egress``) — anti-SSRF
   para REST, MCP, A2A e web: localhost, RFC1918, link-local/metadata
   (``169.254.169.254``), multicast e reservados nunca passam no modo estrito;
3. **Transporte com revalidação a cada redirecionamento**
   (``requisicao_egress``) — um redirect não pode escalar para a rede interna.

Toda negação vira ``SecurityEvent(event_type="egress_negado")`` (best-effort:
o bloqueio acontece mesmo se a gravação falhar). A resolução DNS é injetável
(``resolver``) para testes determinísticos — em produção usa
``socket.getaddrinfo`` e **qualquer** IP não permitido no host já bloqueia
(fail-closed contra DNS rebinding no momento da validação; o residual de
TOCTOU entre validação e conexão é aceito e documentado).
"""

from __future__ import annotations

import ipaddress
import logging
import socket
from collections.abc import Callable
from typing import NoReturn
from urllib.parse import urljoin, urlparse

import httpx
from django.conf import settings

from permissoes.models import SecurityEvent

logger = logging.getLogger(__name__)

DOMINIOS_DEFAULT = [
    "api.openai.com",
    "api.anthropic.com",
    "api.deepseek.com",
    "pypi.org",
    "files.pythonhosted.org",
]

SCHEMAS_EGRESS = frozenset({"http", "https"})

#: Hostnames de metadata cloud bloqueados antes mesmo do DNS (sempre).
HOSTS_METADATA = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
    }
)

REDIRECIONAMENTOS = frozenset({301, 302, 303, 307, 308})


def dominios_permitidos():
    """Retorna a allowlist de domínios configurada."""
    return list(getattr(settings, "EGRESS_ALLOWED_DOMAINS", DOMINIOS_DEFAULT))


class SaidaBloqueada(Exception):
    """Conexão de saída bloqueada pelo filtro."""


def _bloquear_egress(url: str, motivo: str, session_id: str | None = None) -> NoReturn:
    """Audita a negação (best-effort) e interrompe a conexão."""
    logger.warning("Egress bloqueado | %s | %s", url, motivo)
    try:
        SecurityEvent.objects.create(
            session_id=session_id or None,
            event_type="egress_negado",
            action=str(url)[:255],
            reason=str(motivo)[:500],
            severity="HIGH",
        )
    except Exception:
        # Auditoria best-effort: o raise abaixo precisa acontecer mesmo com o
        # banco indisponível (falha logada, nunca silenciosa).
        logger.exception("Falha ao gravar SecurityEvent de egress | %s", url)
    raise SaidaBloqueada(motivo)


def _resolver_padrao(host: str) -> list[str]:
    """Resolve ``host`` em IPs (texto), sem porta."""
    infos = socket.getaddrinfo(host, None)
    return sorted({info[4][0].split("%", 1)[0] for info in infos})


def _motivo_ip(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    permitir_rede_local: bool,
) -> str | None:
    """Classifica um IP; ``None`` = permitido.

    Link-local/metadata, multicast, indefinido e reservados são bloqueados
    **sempre** (inclusive com ``permitir_rede_local=True``). Loopback e IPs
    privados só passam quando a origem (ex.: A2A na LAN) permite rede local.
    """
    if ip.is_link_local:
        return f"link-local/metadata ({ip})"
    if ip.is_multicast:
        return f"multicast ({ip})"
    if ip.is_unspecified:
        return f"endereco nao especificado ({ip})"
    if ip.is_loopback:
        return None if permitir_rede_local else f"loopback ({ip})"
    if ip.is_private:
        return None if permitir_rede_local else f"endereco interno/nao publico ({ip})"
    if ip.is_reserved:
        return f"endereco reservado ({ip})"
    if ip.is_global:
        return None
    return f"endereco interno/nao publico ({ip})"


def validar_egress(
    url: str,
    *,
    exigir_dominio: bool = False,
    permitir_rede_local: bool = False,
    session_id: str | None = None,
    resolver: Callable[[str], list[str]] | None = None,
) -> str:
    """Valida uma URL contra o filtro de egress (anti-SSRF).

    Args:
        url: URL absoluta a validar.
        exigir_dominio: True para exigir também a allowlist de domínios
            (``FiltroDeSaida``) — usada por web/sandbox.
        permitir_rede_local: True para aceitar loopback/privados (A2A em LAN);
            metadata/link-local continua bloqueado sempre.
        session_id: sessão do agente para o ``SecurityEvent``.
        resolver: injetável para testes; padrão ``socket.getaddrinfo``.

    Returns:
        A própria URL quando permitida.

    Raises:
        SaidaBloqueada: esquema inválido, host ausente, credenciais na URL,
            host de metadata, DNS falho ou IP não permitido (auditado).
    """
    try:
        parsed = urlparse(url)
        host = parsed.hostname
    except (TypeError, ValueError) as exc:
        _bloquear_egress(str(url), f"URL invalida: {exc}", session_id)

    if (parsed.scheme or "").lower() not in SCHEMAS_EGRESS:
        _bloquear_egress(
            str(url), f"esquema '{parsed.scheme or '?'}' nao permitido (use http/https)", session_id
        )
    if not host:
        _bloquear_egress(str(url), "URL sem host valido", session_id)
    if parsed.username or parsed.password:
        _bloquear_egress(str(url), "credenciais embutidas na URL nao sao permitidas", session_id)

    host_norm = host.lower().rstrip(".")
    if host_norm in HOSTS_METADATA or any(host_norm.endswith("." + h) for h in HOSTS_METADATA):
        _bloquear_egress(str(url), f"host de metadata bloqueado ('{host_norm}')", session_id)
    if not permitir_rede_local and host_norm == "localhost":
        _bloquear_egress(str(url), "loopback bloqueado no modo estrito ('localhost')", session_id)

    if exigir_dominio:
        FiltroDeSaida().validar(url, session_id or None)

    try:
        ipaddress.ip_address(host_norm)
        ips_brutos: list[str] = [host_norm]
    except ValueError:
        resolver_fn = resolver or _resolver_padrao
        try:
            ips_brutos = resolver_fn(host_norm)
        except OSError as exc:
            _bloquear_egress(str(url), f"host '{host_norm}' nao resolveu ({exc})", session_id)
        if not ips_brutos:
            _bloquear_egress(str(url), f"host '{host_norm}' sem IP resolvido", session_id)

    for bruto in ips_brutos:
        try:
            ip = ipaddress.ip_address(str(bruto).split("%", 1)[0])
        except ValueError:
            _bloquear_egress(
                str(url), f"IP invalido resolvido para '{host_norm}': {bruto}", session_id
            )
        motivo = _motivo_ip(ip, permitir_rede_local=permitir_rede_local)
        if motivo:
            _bloquear_egress(str(url), f"host '{host_norm}' -> {motivo}", session_id)
    return url


def requisicao_egress(
    metodo: str,
    url: str,
    *,
    exigir_dominio: bool = False,
    permitir_rede_local: bool = False,
    session_id: str | None = None,
    resolver: Callable[[str], list[str]] | None = None,
    max_redirecionamentos: int = 5,
    **kwargs,
) -> httpx.Response:
    """Executa uma requisição HTTP revalidando o egress a cada hop.

    ``follow_redirects`` é ignorado: os redirects são seguidos manualmente
    (301/302/303 degradam para GET sem corpo; 307/308 preservam método) e
    **cada** destino passa por ``validar_egress`` — um redirect para
    ``169.254.169.254`` é bloqueado em vez de seguido.

    Args:
        metodo: método HTTP (GET, POST, ...).
        url: URL absoluta.
        exigir_dominio: aplicar também a allowlist de domínios.
        permitir_rede_local: aceitar loopback/privados (A2A em LAN).
        session_id: sessão para o ``SecurityEvent``.
        resolver: injetável para testes.
        max_redirecionamentos: número máximo de hops seguidos.
        **kwargs: repassados ao ``httpx.request`` (headers, json, timeout...).

    Returns:
        Resposta ``httpx`` final (não-redirect ou sem ``Location``).

    Raises:
        SaidaBloqueada: violação de egress em qualquer hop ou loop longo demais.
    """
    kwargs.pop("follow_redirects", None)
    metodo_atual = metodo.upper()
    url_atual = url
    for _ in range(max_redirecionamentos + 1):
        validar_egress(
            url_atual,
            exigir_dominio=exigir_dominio,
            permitir_rede_local=permitir_rede_local,
            session_id=session_id,
            resolver=resolver,
        )
        resp = httpx.request(metodo_atual, url_atual, **kwargs)
        if resp.status_code not in REDIRECIONAMENTOS:
            return resp
        location = resp.headers.get("location")
        if not location:
            return resp
        url_atual = urljoin(url_atual, location)
        if resp.status_code in (301, 302, 303) and metodo_atual not in ("GET", "HEAD"):
            metodo_atual = "GET"
            kwargs.pop("json", None)
            kwargs.pop("data", None)
    _bloquear_egress(
        url_atual,
        f"excedeu {max_redirecionamentos} redirecionamentos sem resposta final",
        session_id,
    )


class FiltroDeSaida:
    """Valida domínios de saída contra a allowlist."""

    def __init__(self, dominios=None):
        self.dominios = set(dominios or dominios_permitidos())

    def _normalizar(self, host):
        return host.lower().rstrip(".")

    def permitido(self, host):
        """Retorna True se o host está na allowlist (exato ou subdomínio)."""
        host = self._normalizar(host)
        for dominio in self.dominios:
            dominio = self._normalizar(dominio)
            if host == dominio or host.endswith("." + dominio):
                return True
        return False

    def validar(self, url, session_id=None):
        """Bloqueia a URL se o host não estiver na allowlist."""
        host = urlparse(url).hostname
        if not host:
            raise SaidaBloqueada(f"URL sem host válido: {url}")
        if not self.permitido(host):
            SecurityEvent.objects.create(
                session_id=session_id,
                event_type="egress_negado",
                action=url,
                reason=f"domínio '{host}' fora da allowlist de saída",
                severity="HIGH",
            )
            logger.warning("Egress bloqueado para %s", host)
            raise SaidaBloqueada(f"Domínio '{host}' não está na allowlist de saída.")
        return True
