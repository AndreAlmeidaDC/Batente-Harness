# TRACE: 008-alta-coesao-baixo-acoplamento | Servidor multi-tenant do EpochDB: X-Tenant, allowlist ORM e registry de instâncias. | sha256:75af9ad4
"""Servidor multi-tenant do EpochDB: X-Tenant, allowlist ORM e registry de instâncias.

O upstream (``epochdb.api.server``) não tem multi-tenant nem allowlist:
esta fachada cada tenant recebe uma instância física isolada em
``<storage>/tenants/<id>`` (M03/D-07). O despatch reutiliza o
``handle_route`` do upstream sem abrir socket (o wrapper adiciona
autenticação por allowlist, ``GET /health`` e ``POST /purge_tenant``).
"""

from __future__ import annotations

import json
import logging
import shutil
import threading
from collections.abc import Callable
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from django.conf import settings
from epochdb import EpochDB
from epochdb.api.server import EpochDBRequestHandler

from rag import config, embeddings
from rag.services.embedder_proxy import EmbedderRemoto, url_embed_interno

logger = logging.getLogger(__name__)

#: Rotas acrescentadas pelo wrapper (o upstream não as conhece).
ROTA_SAUDE = "/health"
ROTA_PURGE = "/purge_tenant"

ERRO_TENANT = "tenant_desconhecido"
ERRO_INSTANCIA = "instancia_indisponivel"


class InstanciaIndisponivel(RuntimeError):
    """Instância do tenant em criação/transição ou falha de criação."""


def tenant_permitido(tenant_id: str) -> Any | None:
    """Allowlist fail-closed: só tenant existente com plano ativo."""
    try:
        identificador = UUID(str(tenant_id))
    except (TypeError, ValueError, AttributeError):
        return None

    from multi_tenant.models import Tenant

    return Tenant.objects.filter(pk=identificador, active_plan_status=Tenant.ACTIVE).first()


def criar_instancia_epochdb(
    tenant_id: str,
    embedder: Any,
    *,
    diretorio_base: str | Path,
    modelo_embedding: str,
    dimensao: int,
    namespace: str | None = None,
) -> EpochDB:
    """Instancia ``EpochDB`` isolada para um tenant, com embedder injetado.

    ``modelo_embedding`` só precisa ser truthy (o embedder real é o injetado);
    a dimensão deve ser a do índice (``DIMENSAO_VETORIAL``). Quando ``namespace``
    é informado (caminho aninhado ``tenant/departamento/setor``), é passado ao
    construtor do EpochDB para isolamento por sub-namespace.
    """
    instancia = EpochDB(
        storage_dir=str(diretorio_base),
        tenant=tenant_id,
        namespace=namespace,
        embedding_model=modelo_embedding,
        dim=dimensao,
        auto_extract=False,
        wal_use_uring=False,
    )
    # O SDK não expõe setter público para o embedder; mesmo padrão de
    # RepositorioRagEpochDB, protegido por teste de contrato (T007).
    instancia._embedder = embedder
    return instancia


def criar_embedder_remoto(tenant_id: str) -> EmbedderRemoto:
    """Embedder B2 do serviço: modelo do tenant resolvido no app (M04).

    O fingerprint casa com o que a view interna de embeddings devolve
    (``config.fingerprint_indice``); divergência vira 409 no app.
    """
    tenant = tenant_permitido(tenant_id)
    if tenant is None:
        raise InstanciaIndisponivel(f"Tenant sem permissão: {tenant_id}")

    url = url_embed_interno(str(getattr(settings, "RAG_EMBED_URL", "") or ""))
    if not url:
        raise InstanciaIndisponivel("RAG_EMBED_URL vazio: serviço sem embedder B2")

    nome, _provedor = embeddings.resolver_modelo_embed(tenant)
    dimensao = config.DIMENSAO_VETORIAL
    return EmbedderRemoto(
        url=url,
        tenant_id=str(tenant.pk),
        dimensao=dimensao,
        fingerprint=config.fingerprint_indice(nome, dimensao),
        token=str(getattr(settings, "RAG_EMBED_TOKEN", "") or ""),
    )


class _Slot:
    """Estado de uma instância em criação (uma por tenant)."""

    __slots__ = ("evento", "instancia", "erro")

    def __init__(self) -> None:
        self.evento = threading.Event()
        self.instancia: Any | None = None
        self.erro: BaseException | None = None


class RegistroEpochDB:
    """Registry de instâncias por tenant, com criação sob lock (M03).

    A criação ocorre em thread própria com ``evento``: quem chega primeiro
    dispara a criação, os demais aguardam; após ``timeout_criacao`` sem
    conclusão respondemos 503 e a criação segue em background (contrato §6:
    "criação/load ≤ 5s antes de 503"). Criação e purge são serializados por
    uma trava por tenant; leituras usam o lock interno do EpochDB.
    """

    def __init__(
        self,
        diretorio_base: str | Path,
        *,
        modelo_embedding: str,
        dimensao: int,
        fabrica_instancia: Callable[..., Any] | None = None,
        fabrica_embedder: Callable[[str], Any] | None = None,
        timeout_criacao: float = 5.0,
    ) -> None:
        if dimensao <= 0:
            raise ValueError("A dimensão do embedding deve ser positiva")
        self.diretorio_base = Path(diretorio_base)
        self.modelo_embedding = modelo_embedding
        self.dimensao = dimensao
        self._timeout_criacao = timeout_criacao
        self._fabrica_embedder = fabrica_embedder or criar_embedder_remoto
        if fabrica_instancia is None:
            fabrica_instancia = partial(
                criar_instancia_epochdb,
                diretorio_base=self.diretorio_base,
                modelo_embedding=modelo_embedding,
                dimensao=dimensao,
            )
        self._fabrica_instancia = fabrica_instancia
        self._slots: dict[str, _Slot] = {}
        self._travas: dict[str, threading.Lock] = {}
        self._mutex = threading.Lock()

    @property
    def tenants_ativos(self) -> tuple[str, ...]:
        """Tenants com instância viva (útil para logs/ops)."""
        with self._mutex:
            return tuple(
                chave[0]
                for chave, slot in self._slots.items()
                if slot.instancia is not None and slot.evento.is_set()
            )

    def obter(
        self,
        tenant_id: str,
        namespace: str | None = None,
    ) -> Any:
        """Instância viva do tenant, criando-a no primeiro uso.

        Quando ``namespace`` é informado (ex. caminho aninhado
        ``tenant/departamento/setor``), a chave do registry é
        ``(tenant_id, namespace)``, permitindo instâncias isoladas por
        sub-namespace dentro de um mesmo tenant.
        """
        chave = (str(tenant_id), str(namespace or ""))
        with self._mutex:
            slot = self._slots.get(chave)
            if slot is None:
                slot = _Slot()
                self._slots[chave] = slot
                iniciar = True
            else:
                iniciar = False

        if iniciar:
            thread = threading.Thread(
                target=self._criar,
                args=(tenant_id, slot, namespace),
                daemon=True,
                name=f"epochdb-{str(tenant_id)[:8]}",
            )
            thread.start()

        if not slot.evento.wait(self._timeout_criacao):
            raise InstanciaIndisponivel(f"Criação excedeu {self._timeout_criacao}s")
        if slot.erro is not None:
            with self._mutex:
                self._slots.pop(chave, None)
            raise InstanciaIndisponivel(str(slot.erro)) from slot.erro
        return slot.instancia

    def esquecer(self, tenant_id: str) -> None:
        """Solta a referência após ``/close`` upstream (que já fechou o banco)."""
        chave = (str(tenant_id), "")
        with self._mutex:
            slot = self._slots.pop(chave, None)
        if slot is not None:
            embedder = getattr(slot.instancia, "_embedder", None)
            fechar = getattr(embedder, "close", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:  # noqa: BLE001 - fechamento é best-effort
                    logger.debug("Falha ao fechar embedder", exc_info=True)

    def purgar(self, tenant_id: str, *, permanente: bool = True) -> bool:
        """Para a instância e apaga ``<storage>/tenants/<id>/`` (M07/LGPD).

        Com ``permanente=False`` apenas fecha/esquece a instância (dados em
        disco permanecem). Idempotente: ausência de instância = sucesso.
        """
        with self._trava_do(tenant_id):
            chave = (str(tenant_id), "")
            with self._mutex:
                slot = self._slots.pop(chave, None)
            if slot is not None:
                slot.evento.wait(self._timeout_criacao)
                self._fechar_slot(slot)
            caminho = self.diretorio_base / "tenants" / str(tenant_id)
            existia = caminho.exists()
            if permanente and existia:
                shutil.rmtree(caminho, ignore_errors=True)
            return existia

    def fechar_tudo(self) -> None:
        """Fecha todas as instâncias (desligamento do processo)."""
        with self._mutex:
            slots = list(self._slots.values())
            self._slots.clear()
        for slot in slots:
            slot.evento.wait(self._timeout_criacao)
            self._fechar_slot(slot)

    def _criar(
        self,
        tenant_id: str,
        slot: _Slot,
        namespace: str | None = None,
    ) -> None:
        with self._trava_do(tenant_id):
            try:
                embedder = self._fabrica_embedder(tenant_id)
                slot.instancia = self._fabrica_instancia(
                    tenant_id,
                    embedder,
                    namespace=namespace,
                )
            except Exception as exc:  # noqa: BLE001 - vira 503, nunca derruba o servidor
                slot.erro = exc
                logger.warning("Criação da instância EpochDB falhou: %s", type(exc).__name__)
            finally:
                slot.evento.set()

    def _fechar_slot(self, slot: _Slot) -> None:
        instancia = slot.instancia
        if instancia is None:
            return
        try:
            instancia.close()
        except Exception:  # noqa: BLE001 - fechamento é best-effort
            logger.warning("Falha ao fechar instância EpochDB", exc_info=True)
        embedder = getattr(instancia, "_embedder", None)
        fechar = getattr(embedder, "close", None)
        if callable(fechar):
            try:
                fechar()
            except Exception:  # noqa: BLE001 - idem
                logger.debug("Falha ao fechar embedder", exc_info=True)

    def _trava_do(self, tenant_id: str) -> threading.Lock:
        with self._mutex:
            return self._travas.setdefault(str(tenant_id), threading.Lock())


class _Despachante(EpochDBRequestHandler):
    """Reaproveita o roteamento do upstream sem abrir conexão de socket."""

    def __init__(self, instancia: Any) -> None:
        # ``BaseHTTPRequestHandler.__init__`` espera um socket; aqui usamos
        # somente ``handle_route``, que depende apenas de ``self.db``.
        self.db = instancia


def _despachar(instancia: Any, caminho: str, dados: dict) -> dict:
    """Traduz uma rota upstream em chamada a ``handle_route``."""
    return _Despachante(instancia).handle_route(caminho, dados)


class EpochDBMultiTenantServer:
    """Wrapper HTTP puro do EpochDB: allowlist, 503 transitório, 404/400."""

    def __init__(
        self,
        *,
        registro: RegistroEpochDB,
        verificar_tenant: Callable[[str], Any] = tenant_permitido,
        verificar_contexto_pleno: Callable[[str, str], bool] | None = None,
    ) -> None:
        self._registro = registro
        self._verificar_tenant = verificar_tenant
        self._verificar_contexto_pleno = verificar_contexto_pleno

    def processar(
        self,
        metodo: str,
        caminho: str,
        headers: Any,
        corpo: Any,
    ) -> tuple[int, dict]:
        """Executa uma requisição e devolve ``(status, carga JSON)``."""
        caminho = str(caminho).split("?", 1)[0]
        if metodo == "GET":
            if caminho == ROTA_SAUDE:
                return 200, {"status": "ok"}
            return 405, {"erro": "metodo_invalido"}
        if metodo != "POST":
            return 405, {"erro": "metodo_invalido"}

        dados = _corpo_json(corpo)
        if dados is None:
            return 400, {"erro": "corpo_invalido"}

        if caminho == ROTA_PURGE:
            return self._purgar(dados, headers)

        tenant_id = _tenant_do_cabecalho(headers)
        if not tenant_id or self._verificar_tenant(tenant_id) is None:
            return 403, {"erro": ERRO_TENANT}

        # Suporte a adaptive query (EpochDB 1.14.x AdaptiveRouter).
        if caminho == "/adaptive_query":
            query = str(dados.get("query", "") or "").strip()
            k = int(dados.get("k", 5) or 5)
            context_window = int(dados.get("context_window", 0) or 0)
            if not query:
                return 400, {"erro": "query_invalida"}
            try:
                instancia = self._registro.obter(tenant_id)
            except InstanciaIndisponivel as exc:
                logger.warning("Instância do tenant indisponível: %s", exc)
                return 503, {"erro": ERRO_INSTANCIA}
            try:
                if hasattr(instancia, "adaptive_query"):
                    memorias = instancia.adaptive_query(query, k=k, context_window=context_window)
                    return 200, {
                        "memories": [
                            {
                                "id": str(m.id),
                                "text": str(m.text),
                                "metadata": dict(m.metadata or {}),
                                "triples": [tuple(t) for t in (m.triples or [])],
                            }
                            for m in memorias
                        ]
                    }
                return 400, {"erro": "adaptive_query_nao_suportado"}
            except Exception:  # noqa: BLE001
                logger.exception("Falha no adaptive_query do EpochDB %s", tenant_id)
                return 500, {"erro": "falha_interna"}

        # Suporte a wildcard de namespace para contexto pleno (EpochDB 1.14.x).
        # O wildcard pode vir em ``namespace`` (raiz do body) ou em
        # ``filters.namespace`` (repassado ao EpochDB). Ambos devem acionar a
        # validação de contexto pleno e a agregação de namespaces.
        namespace_raiz = str(dados.get("namespace", "") or "").strip()
        filtros = dict(dados.get("filters") or {})
        namespace_filtro = str(filtros.get("namespace", "") or "").strip()
        eh_wildcard = namespace_raiz in ("*", "all") or namespace_filtro in ("*", "all")
        if eh_wildcard:
            # Sem uma função de autorização de contexto pleno configurada, o
            # wildcard é recusado por padrão (fail-closed).
            if self._verificar_contexto_pleno is None:
                return 403, {"erro": "contexto_pleno_nao_autorizado"}
            agente_id = str(dados.get("agente_id", "") or "").strip()
            if not agente_id or not self._verificar_contexto_pleno(tenant_id, agente_id):
                return 403, {"erro": "contexto_pleno_nao_autorizado"}

        try:
            instancia = self._registro.obter(tenant_id)
        except InstanciaIndisponivel as exc:
            logger.warning("Instância do tenant indisponível: %s", exc)
            return 503, {"erro": ERRO_INSTANCIA}

        # Repassa o namespace wildcard para o EpochDB via filtros.
        # Quando o namespace é wildcard ("*" / "all"), não filtra por namespace:
        # o EpochDB retorna todos os documentos do tenant (isolamento por tenant
        # já é garantido pelo header X-Tenant).
        if eh_wildcard:
            filtros.pop("namespace", None)
            dados["filters"] = filtros

        try:
            resultado = _despachar(instancia, caminho, dados)
        except ValueError as exc:
            if str(exc).startswith("Unknown route"):
                return 404, {"error": str(exc)}
            return 400, {"erro": str(exc)}
        except Exception:  # noqa: BLE001 - upstream sem padronizar exceções
            logger.exception("Falha na rota do EpochDB %s", caminho)
            return 500, {"erro": "falha_interna"}

        if caminho == "/close":
            self._registro.esquecer(tenant_id)
        return 200, resultado

    def _purgar(self, dados: dict, headers: Any) -> tuple[int, dict]:
        tenant_id = str(dados.get("tenant", "") or "").strip()
        if not tenant_id:
            return 400, {"erro": "tenant_invalido"}
        cabecalhado = _tenant_do_cabecalho(headers)
        if cabecalhado and cabecalhado != tenant_id:
            return 403, {"erro": ERRO_TENANT}
        if self._verificar_tenant(tenant_id) is None:
            return 403, {"erro": ERRO_TENANT}
        permanente = bool(dados.get("hard", True))
        self._registro.purgar(tenant_id, permanente=permanente)
        return 200, {"status": "purga_ok"}


def _tenant_do_cabecalho(headers: Any) -> str:
    if not headers:
        return ""
    itens = headers.items() if hasattr(headers, "items") else ()
    for nome, valor in itens:
        if str(nome).lower() == "x-tenant":
            return str(valor or "").strip()
    return ""


def _corpo_json(corpo: Any) -> dict | None:
    if corpo is None or corpo == b"" or corpo == "":
        return {}
    if isinstance(corpo, bytes):
        try:
            corpo = corpo.decode("utf-8")
        except UnicodeDecodeError:
            return None
    try:
        dados = json.loads(corpo)
    except (TypeError, ValueError):
        return None
    return dados if isinstance(dados, dict) else None


def montar_http(
    servidor: EpochDBMultiTenantServer,
    *,
    host: str = "127.0.0.1",
    porta: int = 0,
) -> ThreadingHTTPServer:
    """Cria o ``ThreadingHTTPServer`` ligado ao wrapper (porta 0 = efêmera)."""
    manipulador = _manipulador_http(servidor)
    return ThreadingHTTPServer((host, porta), manipulador)


def _manipulador_http(
    servidor: EpochDBMultiTenantServer,
) -> type[BaseHTTPRequestHandler]:
    wrapper = servidor

    class Manipulador(BaseHTTPRequestHandler):
        """Camada HTTP fina: traduz requisição em ``servidor.processar``."""

        servidor = wrapper

        def do_GET(self) -> None:
            self._responder("GET")

        def do_POST(self) -> None:
            self._responder("POST")

        def _responder(self, metodo: str) -> None:
            corpo: bytes = b""
            if metodo == "POST":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho) if tamanho else b""
            try:
                status, dados = self.servidor.processar(
                    metodo, urlparse(self.path).path, self.headers, corpo
                )
            except Exception:  # noqa: BLE001 - camada HTTP nunca deixa sockets órfãos
                logger.exception("Falha interna no manipulador HTTP do EpochDB")
                status, dados = 500, {"erro": "falha_interna"}
            carga = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(carga)))
            self.end_headers()
            self.wfile.write(carga)

        def log_message(self, formato: str, *argumentos: Any) -> None:
            if argumentos:
                formato = formato % argumentos
            logger.debug("epochdb-http %s", formato)

    return Manipulador
