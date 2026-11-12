# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução segura das fontes e namespaces de recuperação do EpochDB. | sha256:1875b284
"""Resolução segura das fontes e namespaces de recuperação do EpochDB."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class FonteRecuperacao:
    """Fonte autorizada de memória para uma recuperação do agente."""

    nome: str
    namespace: str
    filtros: dict[str, str]


CAMADAS_COMPARTILHADAS = frozenset({"agente", "departamento", "empresa"})


def _normalizar_uuid(valor: str, campo: str) -> str:
    """Valida um identificador antes de usá-lo em caminho de armazenamento."""
    try:
        return str(UUID(str(valor)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError(f"Identificador inválido para {campo}") from exc


def metadados_escopo(
    metadados: dict[str, Any] | None,
    *,
    tenant_id: str,
    namespace: str,
) -> dict[str, Any]:
    """Fixa tenant/namespace e recusa metadados de outro escopo.

    Args:
        metadados: metadados informados pelo chamador (pode ser ``None``).
        tenant_id: tenant dono do dado.
        namespace: namespace (sessão/agente/departamento/empresa) dono do dado.

    Returns:
        Cópia com ``tenant_id`` e ``rag_namespace`` garantidos.

    Raises:
        ValueError: se o chamador tentar gravar escopo divergente.
    """
    resultado = dict(metadados or {})
    for campo, esperado in (("tenant_id", tenant_id), ("rag_namespace", namespace)):
        recebido = resultado.get(campo)
        if recebido is not None and str(recebido) != esperado:
            raise ValueError(f"Metadado {campo} não corresponde ao escopo atual")
        resultado[campo] = esperado
    return resultado


def filtros_escopo(
    filtros: dict[str, Any] | None,
    *,
    tenant_id: str,
    namespace: str,
) -> dict[str, Any]:
    """Fixa tenant/namespace e recusa filtros de outro escopo.

    Args:
        filtros: filtros informados pelo chamador (pode ser ``None``).
        tenant_id: tenant autorizado para a busca.
        namespace: namespace autorizado para a busca.

    Returns:
        Cópia com ``tenant_id`` e ``rag_namespace`` obrigatórios.

    Raises:
        ValueError: se o chamador tentar buscar escopo divergente.
    """
    resultado = dict(filtros or {})
    for campo, esperado in (("tenant_id", tenant_id), ("rag_namespace", namespace)):
        recebido = resultado.get(campo)
        if recebido is not None and str(recebido) != esperado:
            raise ValueError(f"Filtro {campo} não corresponde ao escopo atual")
        resultado[campo] = esperado
    return resultado


def resolver_fontes_recuperacao(
    *,
    tenant_id: str,
    agente_id: str,
    sessao_id: str,
    departamento_id: str | None,
    camadas: list[str] | None,
) -> list[FonteRecuperacao]:
    """Resolve memória privada e camadas compartilhadas explicitamente ativas.

    A sessão privada sempre é incluída. Departamento, empresa e memória
    persistente do agente só entram quando constam na configuração confiável
    do próprio agente; empresa não é habilitada implicitamente.
    """
    tenant = _normalizar_uuid(tenant_id, "tenant_id")
    agente = _normalizar_uuid(agente_id, "agent_template_id")
    sessao = _normalizar_uuid(sessao_id, "session_id")

    camadas_ativas = list(camadas or [])
    desconhecidas = set(camadas_ativas) - CAMADAS_COMPARTILHADAS
    if desconhecidas:
        raise ValueError(f"Camadas de RAG desconhecidas: {sorted(desconhecidas)}")

    departamento = None
    if "departamento" in camadas_ativas:
        if departamento_id is None:
            raise ValueError("A camada departamento exige departamento_id")
        departamento = _normalizar_uuid(departamento_id, "department_id")

    fontes = [
        FonteRecuperacao(
            nome="sessao",
            namespace=f"sessao:{agente}:{sessao}",
            filtros={
                "tenant_id": tenant,
                "tipo_escopo": "sessao",
                "agent_template_id": agente,
                "session_id": sessao,
            },
        )
    ]

    if "agente" in camadas_ativas:
        fontes.append(
            FonteRecuperacao(
                nome="agente",
                namespace=f"agente:{agente}",
                filtros={
                    "tenant_id": tenant,
                    "tipo_escopo": "agente",
                    "agent_template_id": agente,
                },
            )
        )

    if departamento is not None:
        fontes.append(
            FonteRecuperacao(
                nome="departamento",
                namespace=f"departamento:{departamento}",
                filtros={
                    "tenant_id": tenant,
                    "tipo_escopo": "departamento",
                    "department_id": departamento,
                },
            )
        )

    if "empresa" in camadas_ativas:
        fontes.append(
            FonteRecuperacao(
                nome="empresa",
                namespace="empresa",
                filtros={"tenant_id": tenant, "tipo_escopo": "empresa"},
            )
        )

    return fontes
