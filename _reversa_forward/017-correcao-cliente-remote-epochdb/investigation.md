# Investigation — Feature 017: Correção do Cliente Remoto EpochDB 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 017-correcao-cliente-remote-epochdb  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/017-correcao-cliente-remote-epochdb/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/`

---

## 1. Estado atual da API do EpochDB 1.14.2

Verificado diretamente no pacote instalado via `uv sync` (versão `epochdb==1.14.2`).

### 1.1 Classe `EpochDB` (modo embarcado)

A classe `EpochDB` mantém a mesma assinatura do construtor da versão 1.11.2:

```python
def __init__(
    self,
    storage_dir: str = "./memory",
    embedding_model: Optional[str] = None,
    auto_flush: bool = True,
    dim: int = 384,
    tenant: Optional[str] = None,
    namespace: Optional[str] = None,
    wal_sync_interval: float = 0.0,
    parquet_compression: str = "ZSTD",
    parquet_compression_level: int = 3,
    wal_use_uring: bool = True,
    auto_extract: bool = False,
    extraction_model: Optional[str] = None,
    async_extract: bool = True,
    extraction_workers: int = 1,
    validators: Optional[List[Any]] = None,
    **kwargs
) -> None:
```

Métodos mantidos: `remember`, `remember_batch`, `query`, `multi_hop`, `delete`, `get`, `update`, `propose`, `entity_graph`, `get_entity`, `get_timeline`, `stats`, `flush`, `compact`, `close`, `remember_user_profile`, `get_user_profile`, `remember_skill`, `get_skill`, `list_skills`, `get_hot_summary_snapshot`.

### 1.2 Classe `RemoteEpochDB` (modo remoto) — ALTERADA

Na versão 1.14.2, a classe `RemoteEpochDB` foi reescrita completamente:

```python
def __init__(self, host: str = "127.0.0.1", port: int = 8080):
    self.url = f"http://{host}:{port}"
```

**Métodos disponíveis na 1.14.2:**
- `remember(text, triples=None, metadata=None, consistency=None, memory_type=None) -> str`
- `remember_batch(items: list) -> List[str]`
- `query(text, k=5, min_score=0.0) -> List[Memory]`
- `multi_hop(text, hops=2, k=5, consistency=None) -> List[Memory]`
- `delete(memory_id: str, hard=False) -> None`
- `get(memory_id: str) -> Optional[Memory]`
- `update(memory_id, text=None, metadata=None)`
- `adaptive_query(query, k=5, context_window=0) -> List[Memory]`
- `get_timeline(entity_id=None, start=None, end=None) -> List[Memory]`
- `extract_entities(text) -> List[Entity]`
- `get_entity(entity_id: str) -> Entity`
- `stats() -> dict`
- `compact()`
- `close()`
- `flush()`
- `remember_user_profile(user_id, fact_text, metadata=None) -> str`
- `get_user_profile(user_id) -> List[Memory]`
- `remember_skill(skill_name, description, steps, tool_schema=None, skill_id=None, decision_rules=None, triples=None) -> str`
- `get_skill(skill_name) -> Optional[Memory]`
- `list_skills() -> List[Memory]`

**Parâmetros REMOVIDOS:**
- `tenant_id` — não existe mais no construtor
- `namespace` — não existe mais
- `timeout` — não existe mais
- `token` — não existe mais
- `cliente` — não existe mais
- `tentativas` — não existe mais
- `espera` — não existe mais

**Métodos REMOVIDOS:**
- `guardar` → substituído por `remember`
- `guardar_lote` → substituído por `remember_batch`
- `fechar` → substituído por `close`

---

## 2. Arquivos a modificar

| Arquivo | Alteração esperada |
|---------|-------------------|
| `rag/services/cliente_epochdb.py` | Reescrever `RemoteEpochDB.__init__` para aceitar `(host, port)`; renomear métodos `guardar`→`remember`, `guardar_lote`→`remember_batch`, `buscar`→`query`, `buscar_grafo`→`multi_hop`, `apagar`→`delete`; manter retry em 503/429/timeout; manter header `X-Tenant` |
| `memoria_agentica/services/epoch_adapter.py` | Ajustar `_instanciar_db` para passar `host`/`port` ao `RemoteEpochDB`; remover parâmetros `storage_dir`, `tenant`, `namespace`, `embedding_model`, `dim`, `url`, `token` da chamada ao construtor remoto |

---

## 3. Arquivos de teste a atualizar

| Arquivo | Alteração esperada |
|---------|-------------------|
| `rag/tests/test_cliente_epochdb.py` | Atualizar instânciação de `RemoteEpochDB` para `(host, port)`; atualizar chamadas de método (`guardar`→`remember`, etc.) |
| `memoria_agentica/tests/test_epoch_adapter.py` | Atualizar instânciação de `EpochAdapter` para não passar parâmetros antigos ao `RemoteEpochDB` |

---

## 4. Arquivos NÃO afetados (fora do escopo)

| Arquivo | Motivo |
|---------|--------|
| `rag/services/backend_epochdb.py` | Já funciona com a API 1.14.2 (modo embarcado usa `EpochDB`, não `RemoteEpochDB`) |
| `rag/services/fachada_vetorial_epochdb.py` | Usa `RepositorioRagEpochDB` que chama `cliente_epochdb.py`; se o cliente for corrigido, funciona |
| `rag/services/recuperador_epochdb.py` | Chama `fachada_vetorial_epochdb.py`; não chama `EpochDB` ou `RemoteEpochDB` diretamente |
| `rag/services/grafo_epochdb.py` | Chama `recuperador_epochdb.py`; não chama `EpochDB` ou `RemoteEpochDB` diretamente |
| `pyproject.toml`, `uv.lock` | Já atualizados para `epochdb==1.14.2` na feature 012 |
| `docker-compose.yml` | Serviço `epochdb` já usa a mesma imagem do app; não muda |
| `.env.example`, `.env.producao` | Variáveis de ambiente já estão definidas; não mudam |

---

## 5. Padrão de chamadas remotas (X-Tenant)

No EpochDB 1.14.2, o isolamento por tenant continua sendo feito pelo header HTTP `X-Tenant`. O cliente remoto deve continuar passando esse header em cada requisição. O novo `RemoteEpochDB` não tem parâmetro `tenant_id` no construtor, então o tenant deve ser passado em cada chamada via header.

---

## 6. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| O `RemoteEpochDB` não tem mais parâmetro `tenant_id` | Média | Alto | Passar `X-Tenant` header em cada chamada remota |
| O `RemoteEpochDB` não tem mais parâmetro `timeout` | Média | Médio | Implementar retry com timeout explícito no `cliente_epochdb.py` |
| O `EpochAdapter` passa parâmetros que não existem mais | Alta | Alto | Reescrever `_instanciar_db` para não passar parâmetros antigos ao `RemoteEpochDB` |
| Testes existentes falham com `TypeError` | Alta | Alto | Atualizar `test_cliente_epochdb.py` e `test_epoch_adapter.py` para a nova API |

---

## 7. Mudanças de código esperadas

### `rag/services/cliente_epochdb.py`

```python
class RemoteEpochDB:
    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8080,
        tenant_id: str,
        namespace: str,
        timeout: float = 10.0,
        token: str = "",
        tentativas: int = 3,
        espera: Callable[[float], None] = time.sleep,
    ) -> None:
        ...
    
    def guardar(self, texto, *, metadados=None, triplas=None) -> str:
        # POST /remember com header X-Tenant
        ...
    
    def guardar_lote(self, itens) -> list[str]:
        # POST /remember_batch com header X-Tenant
        ...
    
    def buscar(self, consulta, *, limite=5, filtros=None, min_score=0.0) -> list:
        # POST /query com header X-Tenant
        ...
    
    def buscar_grafo(self, consulta, *, saltos=2, limite=5, filtros=None) -> list:
        # POST /multi_hop com header X-Tenant
        ...
    
    def apagar(self, memory_id, *, permanente=True) -> None:
        # POST /delete com header X-Tenant
        ...
```

### `memoria_agentica/services/epoch_adapter.py`

```python
def _instanciar_db(self, *, modelo_embedding, dimensao, url_embedder, token_embedder):
    storage_dir = getattr(settings, "EPOCHDB_STORAGE_DIR", "")
    url = url_embedder or getattr(settings, "EPOCHDB_URL", "")
    
    if url:
        # Modo remoto
        # Extrair host e porta da URL
        return RemoteEpochDB(
            host=...,  # extrair de url
            port=...,  # extrair de url
            tenant_id=self._tenant_id,
            namespace=self._namespace,
            timeout=...,
            token=token_embedder,
        )
    # Modo embarcado
    return EpochDB(
        storage_dir=storage_dir,
        tenant=self._tenant_id,
        namespace=self._namespace,
        embedding_model=modelo_embedding,
        dim=dimensao,
    )
```

---

## 8. Testes a atualizar

### `rag/tests/test_cliente_epochdb.py`

- Atualizar instânciação de `RemoteEpochDB` para `(host, port)`
- Atualizar chamadas de método (`guardar` → `remember`, `guardar_lote` → `remember_batch`, `buscar` → `query`, `buscar_grafo` → `multi_hop`, `apagar` → `delete`)
- Manter testes de retry em 503/429/timeout

### `memoria_agentica/tests/test_epoch_adapter.py`

- Atualizar instânciação de `EpochAdapter` para não passar `storage_dir`, `tenant`, `namespace`, `embedding_model`, `dim`, `url`, `token` ao `RemoteEpochDB`

---

Gerado por `/reversa-plan` em 2026-12-02