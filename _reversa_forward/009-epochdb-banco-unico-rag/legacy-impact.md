# Impacto no Legado — 009-epochdb-banco-unico-rag

> Feature: `009-epochdb-banco-unico-rag`
> Data: `2026-11-14`
> Estado da política de edição do legado no momento da execução: `allowLegacyEdits: true`, `allowedPaths: []` (projeto inteiro liberado)

## Tabela de arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `rag/models.py` | `TenantRagConfig` | delta-de-dados | HIGH | Removidos campos `neo4j_habilitado`, `neo4j_uri`, `neo4j_username`, `neo4j_password` (migration M2, Fase 3) |
| `rag/models.py` | `RagChunk` | delta-de-dados | MEDIUM | Campo `chroma_id` renomeado para `vetor_id` (migration M1, Fase 4) |
| `rag/migrations/0009_remove_tenantragconfig_neo4j_habilitado_and_more.py` | Migrações RAG | delta-de-dados | HIGH | Remove 4 campos neo4j de `TenantRagConfig` |
| `rag/migrations/0010_drop_rag_embeddings_pgvector.py` | Migrações RAG | delta-de-dados | HIGH | Drop da tabela `rag_embeddings` (coluna vector do pgvector), Fase 5 |
| `rag/migrations/0011_alter_ragchunk_chroma_id.py` | Migrações RAG | delta-de-dados | MEDIUM | Rename `chroma_id` → `vetor_id` |
| `rag/base_vetorial.py` | Backend vetorial Chroma | componente-extinto | HIGH | Módulo apagado (FASE 4) — ChromaDB removido por completo |
| `rag/base_vetorial_pgvector.py` | Backend vetorial pgvector | componente-extinto | HIGH | Módulo apagado (FASE 5) — pgvector removido por completo |
| `rag/backend_vetorial.py` | Seletor de backend vetorial | regra-alterada | MEDIUM | Reduzido a delegação pura à fachada EpochDB; flags `RAG_BACKEND`/`RAG_BACKEND_VETORIAL` removidas |
| `rag/contracts.py` | Protocolo `BackendRAG` | regra-nova | MEDIUM | Contrato único sobre EpochDB; exceções `ServidorIndisponivel`, `TenantDesconhecido` |
| `rag/services/backend_epochdb.py` | Fachada EpochDB | componente-novo | HIGH | Adaptador do contrato `BaseVetorial` sobre `criar_backend_epochdb`, namespaces empresa/departamento/agente |
| `rag/services/cliente_epochdb.py` | Cliente remoto EpochDB | componente-novo | MEDIUM | Cliente HTTP para o servidor EpochDB remoto (prod) |
| `rag/services/escopo_epochdb.py` | Escopo de tenant | componente-novo | MEDIUM | Filtros de escopo `tenant_id` obrigatórios em toda escrita/query |
| `rag/services/politica_modelos.py` | Política de modelos | regra-nova | HIGH | Decisão fail-closed de processamento externo (Gemini); `decidir_envio`/`registrar_decisao`/`segredo_do_provedor` |
| `rag/services/servidor_multitenant.py` | Servidor multi-tenant | componente-novo | HIGH | Wrapper HTTP multi-tenant com allowlist via ORM, registry `tenant→instância` com lock, `/purge_tenant`, `/health`, `/stats` |
| `rag/services/embedder_proxy.py` | Embedder proxy B2 | componente-novo | MEDIUM | `RemoteEmbedder` chama `POST /internal/embed` do app; chave no vault, egress só no app |
| `rag/services/avaliacao.py` | Avaliação de corpus | componente-novo | MEDIUM | Recall@k, MRR, nDCG, precisão de fontes, p95; comparar_paridade entre backends |
| `rag/services/auditoria_rag.py` | Auditoria RAG | componente-novo | MEDIUM | `EventoRecuperacao` redigido (sem segredos/conteúdo sensível) |
| `rag/services/recuperador_epochdb.py` | Recuperador EpochDB | componente-novo | MEDIUM | Recuperação com hook `ao_recuperar`, falha isolada |
| `rag/extrator_grafo.py` | Extrator de grafo | componente-novo | HIGH | `TriplaValidada` frozen, `validar_triplas`, `ExtratorGrafo` com DI; separado do embedder |
| `rag/agregador.py` | Agregador | regra-alterada | MEDIUM | `_normalizar` promovido a `normalizar_nome` (chave de dedup compartilhada) |
| `rag/extracao.py` | Extração | regra-nova | MEDIUM | Orquestra extração de triplas com proveniência/confiança/versão |
| `rag/geracao.py` | Geração | regra-alterada | MEDIUM | Re-apontado para `buscar_grafo` (multi_hop) no namespace do departamento |
| `rag/pipeline.py` | Pipeline RAG | regra-alterada | MEDIUM | Etapa Cypher removida; KG via triplas do EpochDB |
| `rag/views_internal.py` | View interna `/internal/embed` | componente-novo | HIGH | View fina de embeddings com token `RAG_EMBED_TOKEN`, validação de lote, 409 índice incompatível, 502 provedor, log sem textos |
| `rag/urls.py` | Rotas RAG | delta-de-contrato-externo | MEDIUM | Rota `POST /internal/embed/` registrada |
| `rag/embeddings.py` | Geração de embeddings | regra-alterada | MEDIUM | `resolver_modelo_embed`, `fingerprint_indice` movido para `rag/config.py`; `gerar_embeddings` nega antes de vault/rede |
| `rag/config.py` | Config RAG | regra-alterada | MEDIUM | `fingerprint_indice` movido para cá (quebra ciclo models/permissoes); `NEO4J_*`/`CHROMA_DB_PATH` removidos |
| `rag/erros.py` | Erros RAG | regra-nova | BAIXO | `ModelosSemSegredo`, `ProcessamentoExternoNegado` |
| `rag/tests/` | Testes RAG | delta-de-contrato-externo | MEDIUM | Novos testes de contrato, fachada, isolamento, política, extrator, avaliação, auditoria, grafo; regressões verdes |
| `permissoes/models.py` | `SecurityEvent` | delta-de-dados | MEDIUM | Novos tipos de evento `processamento_externo_negado`/`_autorizado` |
| `permissoes/migrations/0002_alter_securityevent_event_type.py` | Migrações permissões | delta-de-dados | BAIXO | Choices de `event_type` atualizados |
| `harness_base_pme/settings/base.py` | Settings Django | delta-de-contrato-externo | HIGH | `RAG_BACKEND_VETORIAL`, `CHROMA_DB_PATH`, `NEO4J_*` removidos; `EPOCHDB_URL`, `EPOCHDB_STORAGE_DIR`, `EPOCHDB_TIMEOUT`, `EPOCHDB_TOKEN`, `RAG_EMBED_URL`, `RAG_EMBED_TOKEN` adicionados; `SANDBOX_VM_*` adicionadas |
| `harness_base_pme/urls.py` | URLs Django | delta-de-contrato-externo | BAIXO | Rota interna de embeddings exposta |
| `docker-compose.yml` | Compose | delta-de-contrato-externo | HIGH | Serviço `neo4j` removido; serviço `epochdb` (mesma imagem do app) adicionado, só rede `backend` |
| `docker-compose.dev.yml` | Compose dev | delta-de-contrato-externo | MEDIUM | Overlay de dev atualizado para EpochDB |
| `.env.example` | Variáveis de ambiente | delta-de-contrato-externo | MEDIUM | `EPOCHDB_*`, `RAG_EMBED_*` adicionados; `NEO4J_*`, `CHROMA_DB_PATH` removidos |
| `pyproject.toml` / `uv.lock` | Dependências | delta-de-contrato-externo | HIGH | `chromadb`, `neo4j`, `pgvector` removidos; `epochdb` adicionado |
| `interface_no_code/views_config.py` | UI configurações | regra-alterada | MEDIUM | Gate de modelo de API pela política corporativa; `_erro_politica_modelo`, `_modelos_bloqueados`, `politica_vigente`, `camadas_por_agente` |
| `interface_no_code/templates/interface_no_code/config_rag.html` | UI configurações | regra-alterada | MEDIUM | Card "Politica de processamento externo"; `<option disabled>` "(bloqueado pela politica)"; seção "Camadas de conhecimento" |
| `rag/recuperador.py` | Recuperador | regra-alterada | HIGH | `CAMADAS_PADRAO` removido — sem `rag_camadas` não há fallback para as 3 camadas (empresa default deny) |
| `docs/operacao.md` | Operação | delta-de-contrato-externo | MEDIUM | Backup quiescido do volume `epochdb_data`, purge LGPD, rollback por tag |
| `AGENTS.md` | Documentação do projeto | delta-de-contrato-externo | BAIXO | Dívida 009 marcada como resolvida |
| `docs/standards/qualidade-estatica.md` | Qualidade estática | delta-de-contrato-externo | BAIXO | Remove menção a chromadb/neo4j no contexto |
| `scripts/smoke_release.sh` | Smoke release | delta-de-contrato-externo | MEDIUM | Etapa 5b: health `/health` no container, ping `EPOCHDB_URL` pela app |

## Diff conceitual por componente

### Armazenamento do RAG (vetor + grafo)
**Antes:** três backends paralelos — ChromaDB (vetor local), pgvector (vetor via Postgres), Neo4j (grafo via Cypher). Cada qual com sua própria fachada, dependências, serviço no compose e settings.
**Depois:** um único backend — EpochDB, operado como servidor HTTP na mesma imagem do app (`manage.py epochdb_server`). Vetores, grafo (triplas via `multi_hop`) e memória recuperável vivem no mesmo motor. O app controla autorização, geração de embeddings (via B2 `/internal/embed`) e extração/validação de triplas.

### Modelo de dados (control plane, Django/Postgres)
**Antes:** `TenantRagConfig` com campos `neo4j_*`; `RagChunk.chroma_id`; tabela `rag_embeddings` com coluna `vector` do pgvector.
**Depois:** campos neo4j removidos; `chroma_id` renomeado para `vetor_id` (ID externo passa a ser o `memory_id` do EpochDB); tabela `rag_embeddings` removida (vetores não vivem mais no control plane).

### Settings e dependências
**Antes:** `RAG_BACKEND_VETORIAL`, `CHROMA_DB_PATH`, `NEO4J_URI/USERNAME/PASSWORD/TIMEOUT`; dependências `chromadb`, `neo4j`, `pgvector`; imagem `pgvector/pgvector:pg16` no CI.
**Depois:** removidos os acima; adicionados `EPOCHDB_URL`, `EPOCHDB_STORAGE_DIR`, `EPOCHDB_TIMEOUT`, `EPOCHDB_TOKEN`, `RAG_EMBED_URL`, `RAG_EMBED_TOKEN`; dependência `epochdb`; compose com serviço `epochdb` apenas na rede `backend` (`internal: true`).

### Segurança e isolamento
**Antes:** isolamento por filtro `tenant_id` (quando aplicado); Neo4j com credenciais; Chroma/pgvector como arquivos locais/extensão.
**Depois:** isolamento em camadas (RN-06) — instância física por tenant (`storage_dir/tenants/<id>`), filtro lógico `tenant_id` obrigatório, rede interna sem porta publicada, `X-Tenant` validado contra allowlist via ORM. Credenciais de provedores nunca chegam ao EpochDB; Gemini só após autorização corporativa fail-checked (RN-02, RN-11).

### Regras de negócio afetadas
- RN-01 (alterada): EpochDB é o único armazenamento do RAG; chroma/pgvector/neo4j removidos integralmente.
- RN-02 (alterada): embeddings gerados pelo app via B2; modelo local padrão; Gemini somente com política corporativa; chave no vault/app.
- RN-03 (mantida): isolamento multi-tenant obrigatório e testado (invariante).
- RN-04 (nova): EpochDB como servidor HTTP num único processo (escritor único).
- RN-05 (mantida): opt-in `RAG_HABILITADO` governa ativação do RAG.
- RN-06 (nova): isolamento em camadas de maior segurança.
- RN-07 (nova): corte limpo — sem migrador de dados; retorno via reindexação de `RagDocumento` PENDING.
- RN-08 (nova): memória privada por tenant+agente+sessão; fontes departamento/empresa opt-in por agente; empresa desabilitada por padrão.
- RN-09 (nova): Postgres/Django permanece fonte de verdade; EpochDB guarda índices/projeções recuperáveis.
- RN-10 (nova): extração de entidades/relações passo explícito do app, separado dos embeddings.

## Preservadas

As seguintes regras de negócio do `_reversa_sdd/domain.md` continuam intactas:
- **RN-03:** isolamento multi-tenant por documentação é obrigatório e testado (invariante, provada por `test_isolamento.py`).
- **RN-05:** opt-in `RAG_HABILITADO` continua governando a ativação do RAG.

## Modificadas

As seguintes regras de negócio do `_reversa_sdd/domain.md` foram alteradas ou removidas:
- **RN-01 (alterada):** de "três backends paralelos" para "EpochDB único".
- **RN-02 (alterada):** de "embeddings locais + BYOK genérico" para "modelo local padrão + Gemini governado por política corporativa via B2".
- Regras associadas a `neo4j_habilitado/uri/username/password` e tabela `rag_embeddings` (coluna vector pgvector): **removidas**.
