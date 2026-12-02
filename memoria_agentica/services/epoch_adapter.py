# TRACE: 008-alta-coesao-baixo-acoplamento | Adaptador EpochDB para memória agêntica. | sha256:ef1589bc
# TRACE: 008-alta-coesao-baixo-acoplamento | Adaptador EpochDB para memória agêntica. | sha256:pendente
"""Adaptador EpochDB para memória agêntica.

Mapeia métodos da camada de memória para a API real do EpochDB 1.11.2.
EpochDB é a fonte da verdade; este adapter é uma camada fina de tradução.
"""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

try:
    from epochdb import EpochDB, RemoteEpochDB
except (
    ImportError
):  # pragma: no cover - EpochDB pode não estar instalado em ambiente de desenvolvimento
    EpochDB = None  # type: ignore[assignment,misc]
    RemoteEpochDB = None  # type: ignore[assignment,misc]

from rag.services.escopo_epochdb import (
    filtros_escopo,
    metadados_escopo,
)

logger = logging.getLogger(__name__)


class EpochAdapter:
    """Adapta a API do EpochDB ao contrato de memória agêntica.

    Suporta modo embarcado (EpochDB) e modo remoto (RemoteEpochDB).
    """

    def __init__(
        self,
        tenant_id: str,
        namespace: str,
        modelo_embedding: str = "",
        dimensao: int = 384,
        url_embedder: str = "",
        token_embedder: str = "",
    ) -> None:
        self._tenant_id = tenant_id
        self._namespace = namespace
        self._modo_remoto = bool(url_embedder or getattr(settings, "EPOCHDB_URL", ""))
        self._db = self._instanciar_db(
            modelo_embedding=modelo_embedding,
            dimensao=dimensao,
            url_embedder=url_embedder,
            token_embedder=token_embedder,
        )

    def _instanciar_db(
        self,
        *,
        modelo_embedding: str,
        dimensao: int,
        url_embedder: str,
        token_embedder: str,
    ):
        """Instancia EpochDB (embarcado) ou RemoteEpochDB (remoto)."""
        if EpochDB is None:
            raise ImportError(
                "epochdb não está instalado. Adicione 'epochdb==1.14.2' ao pyproject.toml."
            )

        storage_dir = getattr(settings, "EPOCHDB_STORAGE_DIR", "")
        url = url_embedder or getattr(settings, "EPOCHDB_URL", "")

        if url:
            # Modo remoto: produção (app + Celery usam serviço epochdb)
            # Extrair host e porta da URL (formato: http://host:port)
            from urllib.parse import urlparse

            parsed = urlparse(url)
            host = parsed.hostname or "127.0.0.1"
            port = parsed.port or 8080

            return RemoteEpochDB(
                host=host,
                port=port,
                tenant_id=self._tenant_id,
                namespace=self._namespace,
                timeout=10.0,
                token=token_embedder,
            )
        # Modo embarcado: dev/teste, processo único (M08: bloqueado para gunicorn/Celery)
        return EpochDB(
            storage_dir=storage_dir,
            tenant=self._tenant_id,
            namespace=self._namespace,
            embedding_model=modelo_embedding,
            dim=dimensao,
        )

    def remember(
        self,
        content: str,
        *,
        memory_type: str = "semantic_note",
        metadata: dict[str, Any] | None = None,
        triples: list[tuple[str, str, str]] | None = None,
        atom_id: str | None = None,
    ) -> str:
        """Armazena memória no EpochDB.

        Injeta tenant_id e rag_namespace nos metadados antes de gravar.
        """
        metadados = metadados_escopo(
            metadata or {},
            tenant_id=self._tenant_id,
            namespace=self._namespace,
        )
        if triples:
            metadados["triples"] = [list(t) for t in triples]

        return self._db.remember(
            text=content,
            triples=triples,
            metadata=metadados,
            memory_type=memory_type,
            atom_id=atom_id,
        )

    def search(
        self,
        query: str,
        *,
        memory_type: str | None = None,
        limite: int = 5,
        min_score: float = 0.0,
        filtros: dict[str, Any] | None = None,
    ) -> list[Any]:
        """Busca memórias vetoriais no EpochDB.

        Injeta tenant_id e rag_namespace nos filtros. Não há paginação nativa;
        o teto é 10.000 itens por chamada.
        """
        filtros_seguros = filtros_escopo(
            filtros or {},
            tenant_id=self._tenant_id,
            namespace=self._namespace,
        )
        if memory_type:
            filtros_seguros["memory_type"] = memory_type

        limite_seguro = min(limite, 50)  # MAX_QUERY_K do EpochDB 1.14.x
        return self._db.query(
            text=query,
            k=limite_seguro,
            filters=filtros_seguros,
            min_score=min_score,
        )

    def propose(
        self,
        content: str,
        *,
        memory_type: str = "semantic_note",
        metadata: dict[str, Any] | None = None,
        triples: list[tuple[str, str, str]] | None = None,
        validators: list[Any] | None = None,
    ) -> dict[str, Any]:
        """Compromisso de duas fases: stage → validação simbólica → commit.

        Com zero validators configurados, validação é pulada (zero overhead).
        Retorna {"status": "APPROVED", "memory_id": ...} ou
        {"status": "REJECTED", "error": ...}.
        """
        metadados = metadados_escopo(
            metadata or {},
            tenant_id=self._tenant_id,
            namespace=self._namespace,
        )
        if triples:
            metadados["triples"] = [list(t) for t in triples]

        return self._db.propose(
            text=content,
            metadata=metadados,
            triples=triples,
        )

    def supersede(
        self,
        old_id: str,
        new_content: str,
        *,
        memory_type: str = "semantic_note",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Sobrescrito por aplicação (não nativo no EpochDB).

        Cria o novo com ``supersedes`` apontando para o antigo e marca o
        antigo com ``superseded_by`` apontando para o novo. A direção do
        vínculo importa: ``superseded_by`` no registro novo invertia a
        leitura (o novo parecia substituído pelo antigo).
        """
        # 1. Cria o novo com referência ao antigo
        metadados = metadados_escopo(
            metadata or {},
            tenant_id=self._tenant_id,
            namespace=self._namespace,
        )
        metadados["supersedes"] = old_id

        new_id = self._db.remember(
            text=new_content,
            metadata=metadados,
            memory_type=memory_type,
        )
        # 2. Marca o antigo como deletado e substituído (um único update
        # preserva as duas chaves no mesmo metadata).
        self._db.update(
            memory_id=old_id,
            metadata={"_deleted": True, "superseded_by": new_id},
        )
        return new_id

    def timeline(
        self,
        *,
        entity_id: str | None = None,
        start: Any = None,
        end: Any = None,
    ) -> list[Any]:
        """Histórico temporal de uma entidade ou de todas as memórias."""
        return self._db.get_timeline(
            entity_id=entity_id,
            start=start,
            end=end,
        )

    def get_hot_summary_snapshot(self, *, user_id: str | None = None) -> str:
        """Snapshot pronto para injeção no system prompt (Memória de Trabalho).

        Combina top 5 fatos de perfil + top 5 skills. Zero latência.
        """
        return self._db.get_hot_summary_snapshot(user_id=user_id)

    def entity_graph(
        self,
        *,
        entity_id: str,
        profundidade: int = 2,
    ) -> dict[str, Any]:
        """Grafo de relações ao redor de uma entidade.

        No modo remoto síncrono (RemoteEpochDB) não existe nativamente;
        usa query + multi_hop como fallback.
        """
        if hasattr(self._db, "entity_graph"):
            return self._db.entity_graph(entity_id=entity_id, depth=profundidade)

        # Fallback para modo remoto síncrono: busca por multi_hop
        resultados = self._db.multi_hop(
            text=entity_id,
            hops=profundidade,
            k=20,
            filters=None,
        )
        nos = set()
        arestas = []
        for m in resultados:
            texto = getattr(m, "text", str(m))
            metadados = getattr(m, "metadata", {}) or {}
            triplas = metadados.get("triples", [])
            for s, p, o in triplas:
                nos.add(s)
                nos.add(o)
                arestas.append({"origem": s, "destino": o, "predicato": p})
        return {"nos": list(nos), "arestas": arestas}

    def get_entity(self, *, entity_id: str) -> dict[str, Any] | None:
        """Recupera uma entidade pelo identificador.

        No modo remoto síncrono (RemoteEpochDB) não existe nativamente;
        usa query como fallback.
        """
        if hasattr(self._db, "get_entity"):
            entidade = self._db.get_entity(entity_id=entity_id)
            if entidade:
                return {
                    "id": getattr(entidade, "id", entity_id),
                    "texto": getattr(entidade, "text", ""),
                    "metadados": getattr(entidade, "metadata", {}),
                }
            return None

        # Fallback para modo remoto síncrono: busca por query
        resultados = self._db.query(
            text=entity_id,
            k=1,
            filters=None,
        )
        if resultados:
            m = resultados[0]
            return {
                "id": getattr(m, "id", ""),
                "texto": getattr(m, "text", ""),
                "metadados": getattr(m, "metadata", {}),
            }
        return None

    def remember_skill(
        self,
        *,
        skill_name: str,
        description: str,
        steps: list[dict[str, Any]],
        tool_schema: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        skill_id: str | None = None,
        decision_rules: list[str] | None = None,
        triples: list[tuple[str, str, str]] | None = None,
    ) -> str:
        """Armazena um procedimento como SKILL atom (Camada 4 - Procedural)."""
        metadados = metadados_escopo(
            metadata or {},
            tenant_id=self._tenant_id,
            namespace=self._namespace,
        )
        metadados["skill_name"] = skill_name
        metadados["title"] = metadados.get("title") or skill_name
        metadados["description"] = description
        metadados["steps"] = steps
        metadados["decision_rules"] = list(decision_rules or [])
        metadados["tool_schema"] = tool_schema or {}
        metadados["type"] = "skill"
        if skill_id:
            metadados["process_id"] = skill_id
            metadados["skill_id"] = skill_id

        step_bits = []
        for i, step in enumerate(steps or []):
            num = step.get("step_num", i + 1)
            action = step.get("action", "")
            details = step.get("details", "")
            bit = f"Step {num}: {action}"
            if details:
                bit += f" — {details}"
            step_bits.append(bit)

        text_payload = f"SKILL [{skill_name}]: {description}\nSteps: " + "; ".join(step_bits)
        if metadados["decision_rules"]:
            text_payload += "\nRules: " + "; ".join(metadados["decision_rules"])

        if triples is None:
            triples = [(skill_name, "is_skill", skill_id or skill_name)]
            for i, step in enumerate(steps or []):
                num = step.get("step_num", i + 1)
                action = (step.get("action") or "").replace('"', "").replace("'", "")
                if action:
                    triples.append((skill_id or skill_name, f"has_step_{num}", action))

        return self._db.remember(
            text=text_payload,
            triples=triples,
            metadata=metadados,
            memory_type="skill",
            atom_id=skill_id,
        )

    def get_skill(self, *, skill_name: str) -> Any | None:
        """Recupera um skill procedural pelo nome."""
        return self._db.get_skill(skill_name=skill_name)

    def list_skills(self) -> list[Any]:
        """Lista todos os skills procedurais armazenados."""
        return self._db.list_skills()

    def fechar(self) -> None:
        """Fecha a instância EpochDB."""
        if hasattr(self._db, "close"):
            self._db.close()

    def esquecer(self, memory_id: str, *, hard: bool = False) -> None:
        """Remove ou marca memória como excluída no EpochDB.

        Usa ``delete`` nativo quando disponível; caso contrário aplica
        soft-delete por metadados ``_deleted=True``.
        """
        db = self._db
        delete = getattr(db, "delete", None)
        if callable(delete):
            try:
                delete(memory_id, hard=hard)
                return
            except TypeError:
                delete(memory_id)
                return
        update = getattr(db, "update", None)
        if callable(update):
            update(memory_id=memory_id, metadata={"_deleted": True, "_deleted_hard": bool(hard)})
