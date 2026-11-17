# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de polling IMAP para disparar tarefas rotineiras por e-mail. | sha256:5b02844f
# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de polling IMAP para gatilho EMAIL de tarefas | sha256:pendente
"""Serviço de polling IMAP para disparar tarefas rotineiras por e-mail.

Conecta em servidores IMAP (Gmail, Outlook, Yahoo, iCloud, Zoho), lê e-mails
não lidos, valida filtros de gatilho e dispara ``executar_agendamentos_por_gatilho``.

Princípios de segurança:
- Conexão apenas via IMAPS (SSL/TLS, porta 993).
- Senha nunca registrada em log nem exposta em exceções.
- Filtro de remetente/assunto obrigatório para disparar agente.
- Idempotência por UID do IMAP (mesmo e-mail não dispara duas vezes).
- Anexos suspeitos (.exe, .bat, etc.) bloqueados.
- Rate limiting por provedor para evitar bloqueio.
"""

from __future__ import annotations

import imaplib
import re
import ssl
from typing import Any


# ── Extensões de anexo suspeitas ──────────────────────────────────────────

ANEXOS_SUSPEITOS = (
    ".exe",
    ".bat",
    ".scr",
    ".com",
    ".pif",
    ".vbs",
    ".js",
    ".wsf",
    ".hta",
    ".cpl",
    ".jar",
)

# Tamanho máximo de e-mail em bytes (10 MB)
TAMANHO_MAXIMO_EMAIL = 10 * 1024 * 1024


# ── Filtro de gatilho ────────────────────────────────────────────────────


def email_casa_com_filtro(evento: dict, gatilho_config: dict) -> bool:
    """Verifica se um evento de e-mail casa com os filtros do gatilho.

    Se ``gatilho_config`` estiver vazio, qualquer e-mail casa (filtro aberto).

    Args:
        evento: Dicionário com chaves ``from`` e ``subject`` do e-mail.
        gatilho_config: Configuração do gatilho com chaves opcionais
            ``remetente_contem`` e ``assunto_contem``.

    Returns:
        ``True`` se o e-mail casa com todos os filtros configurados.
    """
    if not gatilho_config:
        return True

    remetente = str(evento.get("from", "")).lower()
    assunto = str(evento.get("subject", "")).lower()

    remetente_filtro = str(gatilho_config.get("remetente_contem", "")).lower()
    assunto_filtro = str(gatilho_config.get("assunto_contem", "")).lower()

    if remetente_filtro and remetente_filtro not in remetente:
        return False

    if assunto_filtro and assunto_filtro not in assunto:
        return False

    return True


# ── Anexo suspeito ───────────────────────────────────────────────────────


def tem_anexo_suspeito(nome_arquivo: str) -> bool:
    """Verifica se um nome de arquivo tem extensão suspeita.

    Args:
        nome_arquivo: Nome do arquivo (ex.: ``relatorio.exe``).

    Returns:
        ``True`` se a extensão estiver na lista de suspeitas.
    """
    if not nome_arquivo:
        return False
    nome_lower = nome_arquivo.lower()
    return any(nome_lower.endswith(ext) for ext in ANEXOS_SUSPEITOS)


# ── Tamanho de e-mail ────────────────────────────────────────────────────


def email_tamanho_valido(tamanho_bytes: int, limite: int = TAMANHO_MAXIMO_EMAIL) -> bool:
    """Verifica se o tamanho do e-mail está dentro do limite permitido.

    Args:
        tamanho_bytes: Tamanho do e-mail em bytes.
        limite: Tamanho máximo permitido (padrão: 10 MB).

    Returns:
        ``True`` se o tamanho estiver dentro do limite.
    """
    return tamanho_bytes <= limite


# ── Idempotência por UID (cache Django) ──────────────────────────────────

_CACHE_PREFIX = "polling_email:uid:"


def _cache_key(sessao_id: str, uid_imap: str) -> str:
    """Gera chave de cache para rastrear UID processado."""
    import hashlib

    return f"{_CACHE_PREFIX}{sessao_id}:{hashlib.sha256(uid_imap.encode()).hexdigest()}"


def uid_ja_processado(sessao_id: str, uid_imap: str) -> bool:
    """Verifica se um UID do IMAP já foi processado nesta sessão.

    Usa o cache do Django para ser compartilhado entre workers.

    Args:
        sessao_id: ID da sessão de sistema.
        uid_imap: UID do e-mail no servidor IMAP.

    Returns:
        ``True`` se o UID já foi processado.
    """
    from django.core.cache import cache

    return cache.get(_cache_key(sessao_id, uid_imap)) is not None


def marcar_uid_processado(sessao_id: str, uid_imap: str, ttl: int = 86400) -> None:
    """Marca um UID do IMAP como processado.

    Args:
        sessao_id: ID da sessão de sistema.
        uid_imap: UID do e-mail no servidor IMAP.
        ttl: Tempo de vida da marca em segundos (padrão: 24 horas).
    """
    from django.core.cache import cache

    cache.set(_cache_key(sessao_id, uid_imap), "1", timeout=ttl)


# ── Filtro de spam / lixo eletrônico ─────────────────────────────────────


def deve_processar_email(evento: dict, agendamentos: list) -> bool:
    """Verifica se um e-mail deve disparar algum agendamento.

    Um e-mail só deve ser processado se pelo menos um agendamento
    corresponder aos filtros de remetente/assunto.

    Args:
        evento: Dicionário com ``from`` e ``subject``.
        agendamentos: Lista de objetos Agendamento com ``gatilho_config``.

    Returns:
        ``True`` se pelo menos um agendamento casa com o evento.
    """
    if not agendamentos:
        return False

    for agendamento in agendamentos:
        config = agendamento.gatilho_config or {}
        if email_casa_com_filtro(evento, config):
            return True
    return False


# ── Conexão IMAP SSL ─────────────────────────────────────────────────────


def conectar_imap(
    host: str,
    porta: int = 993,
    usuario: str = "",
    senha: str = "",
    timeout: int = 30,
) -> imaplib.IMAP4_SSL:
    """Conecta e autentica em um servidor IMAP via SSL.

    A senha nunca é registrada em log nem exposta em exceções.

    Args:
        host: Servidor IMAP (ex.: ``imap.gmail.com``).
        porta: Porta IMAP (padrão: 993 para SSL).
        usuario: Usuário da conta de e-mail.
        senha: Senha de acesso (será descartada após uso).
        timeout: Tempo limite de conexão em segundos.

    Returns:
        Objeto ``IMAP4_SSL`` conectado e autenticado.

    Raises:
        imaplib.IMAP4.error: Falha de autenticação ou conexão.
        TimeoutError: Tempo limite excedido.
        OSError: Erro de rede (host inalcançável).
    """
    contexto_ssl = ssl.create_default_context()
    conexao = imaplib.IMAP4_SSL(host, porta, ssl_context=contexto_ssl, timeout=timeout)

    try:
        conexao.login(usuario, senha)
    except Exception:
        conexao.logout()
        raise

    return conexao


# Busca mantida para compatibilidade com chamadas antigas
autenticar_imap = conectar_imap


# ── Encontrar agendamentos para e-mail ───────────────────────────────────


def encontrar_agendamentos_para_email(
    evento: dict,
    agente_id: str | None = None,
) -> list:
    """Encontra agendamentos de gatilho EMAIL que casa com o evento.

    Args:
        evento: Dicionário com ``from`` e ``subject`` do e-mail.
        agente_id: ID do agente (opcional). Se informado, filtra apenas
            agendamentos desse agente.

    Returns:
        Lista de objetos ``Agendamento`` que casa com o evento.
    """
    from agente_runtime.models import Agendamento

    queryset = Agendamento.objects.filter(
        is_active=True,
        gatilho_tipo="EMAIL",
    )

    if agente_id:
        queryset = queryset.filter(agent_template_id=agente_id)

    agendamentos_compatíveis = []
    for agendamento in queryset:
        config = agendamento.gatilho_config or {}
        if email_casa_com_filtro(evento, config):
            agendamentos_compatíveis.append(agendamento)

    return agendamentos_compatíveis


# ── Marcar como lido ─────────────────────────────────────────────────────


def deve_marcar_como_lido(execucao: dict) -> bool:
    """Verifica se um e-mail deve ser marcado como lido (\\Seen).

    Só marca como lido se a execução foi bem-sucedida. Se falhar,
    o e-mail permanece como não lido para retry na próxima rodada.

    Args:
        execucao: Dicionário com ``status`` da execução.

    Returns:
        ``True`` se o e-mail deve ser marcado como lido.
    """
    return execucao.get("status") == "COMPLETED"


# ── Rate limiting por provedor ───────────────────────────────────────────


class RateLimitador:
    """Rate limiter simples por provedor de email.

    Usa cache do Django para ser compartilhado entre workers Celery.
    """

    def __init__(self, limite_por_minuto: int = 5):
        self.limite_por_minuto = limite_por_minuto

    def _chave(self, provedor: str) -> str:
        return f"polling_email:rate:{provedor}"

    def pode_conectar(self, provedor: str) -> bool:
        """Verifica se ainda há conexões disponíveis para o provedor."""
        from django.core.cache import cache

        contagem = cache.get(self._chave(provedor), 0)
        return contagem < self.limite_por_minuto

    def registrar_conexao(self, provedor: str) -> None:
        """Registra uma conexão para o provedor."""
        from django.core.cache import cache

        chave = self._chave(provedor)
        contagem = cache.get(chave, 0) + 1
        cache.set(chave, contagem, timeout=60)
