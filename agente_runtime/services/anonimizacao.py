# TRACE: 008-alta-coesao-baixo-acoplamento | Anonimização de dados pessoais antes de enviar para modelos LLM. | sha256:93a51c5c
# TRACE: 008-alta-coesao-baixo-acoplamento | Anonimização PII para LLM | sha256:pendente
"""Anonimização de dados pessoais antes de enviar para modelos LLM externos.

Detecta CPF, CNPJ, email, telefone, CEP, cartão de crédito e aplica máscara
reversível por sessão/tenant. O mapa de desanonimização é mantido no cache do
Django, permitindo que o LLM receba apenas texto anonimizado enquanto a
exibição humana restaura os dados originais.

Princípios de segurança:
- Nunca envia PII bruta para LLM externo
- Maiscara é reversível apenas para exibição interna
- Isolamento por tenant e sessão
- Auditoria de tudo o que sai/entra
"""

from __future__ import annotations

import hashlib
import logging
import re
import uuid
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)

# Padrões de detecção PII
_PADROES_PII = {
    "cpf": re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),
    "cnpj": re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"),
    "email": re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
    "telefone": re.compile(r"\b\(?\d{2}\)?\s?\d{4,5}-?\d{4}\b"),
    "cep": re.compile(r"\b\d{5}-?\d{3}\b"),
    "cartao_credito": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
}

# Prefixos de token para cada tipo de PII
_TOKEN_PREFIXOS = {
    "cpf": "CPF",
    "cnpj": "CNPJ",
    "email": "EMAIL",
    "telefone": "TEL",
    "cep": "CEP",
    "cartao_credito": "CARTÃO",
    "nome": "NOME",
    "endereco": "ENDEREÇO",
}

# TTL do mapa de desanonimização: 24 horas
_MAPEAMENTO_TTL_SEGUNDOS = 24 * 60 * 60


def _chave_cache(sessao_id: str, tenant_id: str) -> str:
    """Gera chave de cache para o mapa de desanonimização."""
    return f"anon_map:{tenant_id}:{sessao_id}"


def _gerar_token(tipo: str, valor: str, tenant_id: str, sessao_id: str = "") -> str:
    """Gera token determinístico para um valor sensível.

    Usa hash SHA256 do tenant + sessão + valor para garantir que o mesmo valor
    sempre gere o mesmo token dentro do mesmo tenant e sessão.
    """
    hash_valor = hashlib.sha256(f"{tenant_id}:{sessao_id}:{valor}".encode()).hexdigest()[:8]
    prefixo = _TOKEN_PREFIXOS.get(tipo, "DADO")
    return f"[{prefixo}_{hash_valor}]"


def detectar_pii(texto: str) -> list[dict[str, Any]]:
    """Detecta dados pessoais em um texto.

    Returns:
        Lista de dicionários com tipo, valor, inicio e fim, ordenados
        por posição decrescente (para substituição segura).
    """
    encontrados: list[dict[str, Any]] = []
    for tipo, padrao in _PADROES_PII.items():
        for match in padrao.finditer(texto):
            encontrados.append(
                {
                    "tipo": tipo,
                    "valor": match.group(0),
                    "inicio": match.start(),
                    "fim": match.end(),
                }
            )
    # Ordena de trás para frente para substituição segura
    encontrados.sort(key=lambda x: x["inicio"], reverse=True)
    return encontrados


def mascarar_pii(texto: str, sessao_id: str, tenant_id: str) -> tuple[str, dict[str, str]]:
    """Substitui dados pessoais por tokens reversíveis.

    Args:
        texto: Texto original (ex: saída de uma tool ou mensagem do usuário).
        sessao_id: ID da sessão para isolar o mapa.
        tenant_id: ID do tenant para isolamento entre empresas.

    Returns:
        Tupla (texto_mascarado, mapa) onde mapa associa token -> valor original.
    """
    chave_cache = _chave_cache(sessao_id, tenant_id)
    mapa: dict[str, str] = cache.get(chave_cache, {})

    ocorrencias = detectar_pii(texto)
    texto_saida = texto

    for oc in ocorrencias:
        tipo = oc["tipo"]
        valor = oc["valor"]

        # Verifica se o valor já tem um token atribuído (reutilizar para consistência)
        token_existente = None
        for tok, val in mapa.items():
            if val == valor:
                token_existente = tok
                break

        if token_existente:
            token = token_existente
        else:
            token = _gerar_token(tipo, valor, tenant_id, sessao_id)
            # Garante unicidade do token dentro da sessão
            while token in mapa:
                token = _gerar_token(tipo, valor + uuid.uuid4().hex[:8], tenant_id, sessao_id)

        mapa[token] = valor
        inicio, fim = oc["inicio"], oc["fim"]
        texto_saida = texto_saida[:inicio] + token + texto_saida[fim:]

    # Persiste o mapa atualizado
    cache.set(chave_cache, mapa, timeout=_MAPEAMENTO_TTL_SEGUNDOS)

    return texto_saida, mapa


def _segsredo_token() -> str:
    """Gera um segmento aleatório para evitar colisão de token."""
    import uuid

    return uuid.uuid4().hex[:8]


def desmascarar_pii(
    texto_mascarado: str, sessao_id: str, tenant_id: str, mapa: dict[str, str] | None = None
) -> str:
    """Restaura valores originais a partir de texto mascarado.

    Usado APENAS para exibição interna (nunca para envio ao LLM externo).

    Args:
        texto_mascarado: Texto com tokens de anonimização.
        sessao_id: ID da sessão.
        tenant_id: ID do tenant.
        mapa: Mapa opcional de token -> valor. Se não fornecido, carrega do cache.

    Returns:
        Texto com valores originais restaurados.
    """
    chave_cache = _chave_cache(sessao_id, tenant_id)
    if mapa is None:
        mapa = cache.get(chave_cache, {})

    if not mapa:
        return texto_mascarado

    texto_saida = texto_mascarado
    # Substitui do token mais longo para o mais curto para evitar sobreposição
    for token in sorted(mapa.keys(), key=len, reverse=True):
        valor = mapa[token]
        texto_saida = texto_saida.replace(token, valor)

    return texto_saida


def anonimizar_para_llm(texto: str, sessao_id: str, tenant_id: str) -> dict[str, Any]:
    """Anonimiza texto para envio seguro a modelo LLM externo.

    Returns:
        Dicionário com:
        - texto_anonimizado: texto com PII substituída por tokens
        - mapa_desmascaramento: cópia do mapa (para uso interno apenas)
        - tem_pii: se houve detecção de dados sensíveis
    """
    texto_anonimizado, mapa = mascarar_pii(texto, sessao_id, tenant_id)
    return {
        "texto_anonimizado": texto_anonimizado,
        "mapa_desmascaramento": dict(mapa),
        "tem_pii": len(mapa) > 0,
    }


def limpar_sessao(sessao_id: str, tenant_id: str) -> None:
    """Remove o mapa de desanonimização de uma sessão."""
    chave_cache = _chave_cache(sessao_id, tenant_id)
    cache.delete(chave_cache)


def texto_tem_pii(texto: str) -> bool:
    """Verifica se o texto contém dados pessoais sensíveis."""
    return len(detectar_pii(texto)) > 0
