# TRACE: 008-alta-coesao-baixo-acoplamento | Contratos da fronteira RAG: fachada ''BackendRAG'' e erros de transporte. | sha256:6d5fea6d
"""Contratos da fronteira RAG: fachada ``BackendRAG`` e erros de transporte.

O runtime depende deste Protocol, não do EpochDB concreto (D-01/fachada
única): as implementações embarcada e remota satisfazem o mesmo contrato.

A purga por tenant (``POST /purge_tenant``) **não** faz parte desta fachada:
é contrato do servidor multi-tenant (T011), que é quem detém o registro de
instâncias e o diretório de armazenamento.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from rag.erros import RagErro


@dataclass(frozen=True)
class MemoriaEpochDB:
    """Memória devolvida por uma busca, no formato comum aos dois modos.

    Os nomes espelham o SDK upstream (``Memory``) para que o leitor não
    precise saber se o backend está embarcado ou remoto. A proveniência
    audítável (``fonte``, ``namespace``) é montada depois pelo recuperador.
    """

    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    triples: tuple[tuple[str, str, str], ...] = ()


class ServidorIndisponivel(RagErro):
    """EpochDB remoto inacessível, com timeout ou respondendo 503.

    Transitório: o chamador pode tentar de novo (3 tentativas, backoff
    1s/2s/4s). A mensagem nunca inclui corpo de resposta.
    """

    def __init__(self, detalhe: str = "") -> None:
        msg = "Servidor EpochDB indisponivel"
        super().__init__(f"{msg}: {detalhe}" if detalhe else f"{msg}.")


class TenantDesconhecido(RagErro):
    """Tenant recusado pelo servidor (403, fora da allowlist).

    Não é transitório: falha alto e **nunca** é silenciado — vazamento de
    escopo não pode virar resultado vazio.
    """

    def __init__(self, tenant_id: str = "") -> None:
        msg = "Tenant nao autorizado para o EpochDB"
        super().__init__(f"{msg}: {tenant_id}" if tenant_id else f"{msg}.")


class ValidacaoEpochDB(RagErro):
    """Requisição recusada pelo EpochDB (400) por payload inválido.

    Sem retry; o log registra o detalhe, nunca o corpo completo.
    """

    def __init__(self, detalhe: str = "") -> None:
        msg = "Requisicao recusada pelo EpochDB"
        super().__init__(f"{msg}: {detalhe}" if detalhe else f"{msg}.")


@runtime_checkable
class BackendRAG(Protocol):
    """Operações de persistência e busca exigidas do backend do RAG.

    Toda implementação isola o escopo físico (tenant/namespace) e rejeita
    metadados ou filtros que não correspondam a ele.
    """

    def guardar(
        self,
        texto: str,
        *,
        metadados: dict[str, Any] | None = None,
        triplas: list[tuple[str, str, str]] | None = None,
    ) -> str:
        """Armazena uma memória e devolve o identificador."""
        ...

    def guardar_lote(self, itens: list[dict[str, Any]]) -> list[str]:
        """Armazena vários itens em uma chamada (ingestão multi-chunk)."""
        ...

    def buscar(
        self,
        consulta: str,
        *,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
    ) -> list[Any]:
        """Recupera memórias vetoriais dentro do escopo atual.

        Cada item expõe ``id``, ``text``, ``metadata`` e ``triples``
        (ver ``MemoriaEpochDB``).
        """
        ...

    def buscar_grafo(
        self,
        consulta: str,
        *,
        saltos: int = 2,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
    ) -> list[Any]:
        """Recupera relações do grafo dentro do escopo atual.

        Cada item expõe ``id``, ``text``, ``metadata`` e ``triples``
        (ver ``MemoriaEpochDB``).
        """
        ...

    def apagar(self, memory_id: str, *, permanente: bool = True) -> None:
        """Remove uma memória pelo identificador."""
        ...

    def fechar(self) -> None:
        """Libera recursos (instância, cliente HTTP) da implementação."""
        ...
