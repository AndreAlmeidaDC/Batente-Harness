# Actions — EpochDB como banco único do RAG

> Feature: `009-epochdb-banco-unico-rag`
> Total: **48 ações** | TDD (teste antes do código) | Gates por fase: ruff, format, ratchet, migrations, traceability
> Prioridades e melhorias M01–M13: ver `melhorias.md`

---

## FASE 0: Spike + fachada + contrato (P0/P1)

- [X] **T000** **[M01·P0]** Spike: `uv add epochdb` em cp314 **(executado em cp313 — versão decidida em sessão; wheels OK + injeção `_embedder` provada nos testes)** (wheels de hnswlib/pyarrow/z3-solver/intervaltree/pint) + prova de injeção `instancia._embedder = fake` (F13) — sem código de produto ainda
- [X] **T000b** **[M03·P0]** `test_env_e_rede.py` verde (dívida 008) + `EPOCHDB_*`/`RAG_EMBED_*`/`RAG_BACKEND` no `.env.example`
- [X] **T001** `rag/contracts.py`: Protocol `BackendRAG` (remember/query/multi_hop/delete/purge_tenant) + exceções (`ServidorIndisponivel`, `TenantDesconhecido`)
- [X] **T002** Teste `rag/tests/test_fachada_imports.py`: varre `rag/` e falha se algum módulo fora de `rag/services/` importa `epochdb`, `chromadb`, `neo4j` ou `pgvector`
- [X] **T003** `rag/services/backend_epochdb.py`: seletor de modo — `EPOCHDB_URL` setada → `RemoteEpochDB` + header `X-Tenant`; vazia → instância embarcada (`EPOCHDB_STORAGE_DIR`; **recusa** se `workers > 1` ou processo Celery worker real [M08·P2]); ingestão via `/remember_batch` [M11·P2]; cabeçalho TRACE
- [X] **T004** Teste `rag/tests/test_contrato_backend.py`: escrita+busca nos **dois modos** (embarcado com `tmp_path`; remoto com falso servidor); valida dimensão/fingerprint do índice
- [X] **T005** **[M04·P1]** Teste `rag/tests/test_embedder_remoto.py`: falso app responde `/internal/embed` → `EmbedderRemoto.encode` devolve vetor na dimensão configurada; modelo incompatível falha; token inválido → 403
- [X] **T006** **[M04·P1]** `rag/views_internal.py` + rota `/internal/embed/`: view fina → `rag/embeddings.gerar_embeddings(tenant=...)`; token `RAG_EMBED_TOKEN` (contrato `interfaces/embed-internal.md`)
- [X] **T007** **[M04/M05·P1]** `epochdb_server` injeta `RemoteEmbedder`/`EmbedderDireto` antes do primeiro encode; `auto_extract=False`; recebe triplas validadas via `metadata.triples`
- [X] **T008** Resolver de política fail-closed para local/Gemini: permissão corporativa, vault/app, fingerprint modelo/dimensão; política negada não dispara rede **(model `PoliticaProcessamentoExterno` sem FK de tenant — fonte autoritativa p/ L-04, `habilitado=False` + `provedores_autorizados` CSV, ausência/flag/lista vazia = nega [RN-02]; `rag/services/politica_modelos.py` com `decidir_envio`/`registrar_decisao`/`segredo_do_provedor` [vault > `embedding_api_key`, alias `gemini≡google`], auditoria `SecurityEvent` `processamento_externo_negado`/`_autorizado` sem conteúdo/chave, `fingerprint_indice` movido p/ `rag/config.py` p/ quebrar ciclo; gate em `gerar_embeddings` nega **antes** de vault/rede e a view responde `403 provedor_nao_autorizado`)**
- [X] **T009** Extrator de grafo separado do embedder: validar triplas e registrar confiança, origem documento/chunk e versão do modelo; cobrir local e Gemini governado **(`rag/extrator_grafo.py`: `TriplaValidada` frozen (confianca, documento_id, chunk_id, extrator, provedor) com `.tupla` p/ `metadata.triples` e `.metadados` p/ proveniencia, `validar_triplas` (schema, sem auto-relacao, confianca em [0,1] com default 0.5, dedup pela maior confianca, proveniencia obrigatoria -> ValueError) e `ExtratorGrafo` com DI (`roteador`, `extrair_llm`); provedor via `RoteadorLLM.resolver_provedor`+`plan_model` (versao do extrator), `provedor_externo` (Ollama=local, resto=externo) reusa `politica_modelos.decidir_envio`/`registrar_decisao(operacao="extracao")` e nega antes do LLM; `agregador._normalizar` promovido a `normalizar_nome`, prompt de extracao pede `confianca`, `decidir_envio(dimensao=None)` p/ decisoes sem indice)**
- [X] **T007b** Gates: ruff check/format, makemigrations --check, validate_traceability exit 0

## FASE 1: Servidor multi-tenant (P1/P2)

- [X] **T010** Teste `rag/tests/test_servidor_multitenant.py`: `X-Tenant` roteia à instância correta; tenant fora da allowlist → erro; cross-tenant retorna vazio
- [X] **T011** `rag/services/servidor_multitenant.py` + management command `rag/management/commands/epochdb_server.py`: handler `X-Tenant` → registry de `EpochDB(tenants/<id>, tenant=<id>)` com lock; allowlist via ORM (`multi_tenant.Tenant`); **`POST /purge_tenant`** [M07·P1] (para instância → rm dir → dropa registry) e `GET /health`
- [X] **T011b** **[M07·P1]** Teste `rag/tests/test_purge_tenant.py`: 2 tenants → purge A → B íntegro, A vazio; rota idempotente
- [X] **T012** Teste de cliente remoto com falso servidor + timeout + erro quando fora do ar
- [X] **T013** Healthcheck `POST /stats` + `GET /health`; teste de disponibilidade
- [X] **T014** Matriz de isolamento: dois tenants, agentes e sessões; memória privada não cruza; fontes de departamento/empresa exigem flags por agente; empresa default deny e escopo forjado falha
- [X] **T013b** Gates: ruff, format, ratchet, django check, traceability
- [X] **T011c** Teste `rag/tests/test_comando_epochdb_server.py`: comando sem `RAG_EMBED_URL`/`EPOCHDB_STORAGE_DIR` falha alto (`CommandError`); com config monta servidor e encerra com `server_close()`

## FASE 2: Embeddings B2 + liga da flag (P1)

- [X] **T020** Teste end-to-end: modelo local em `/internal/embed`; indexação/query compatíveis com fingerprint e dimensão do índice **(`rag/tests/test_e2e_embed_local.py`, 3 testes com o modelo local real sem vetor fake: view devolve `provedor=local`/`dim`/`fingerprint` coerentes com `TenantRagConfig` e `409 indice_incompativel` para fingerprint divergente; `criar_backend_epochdb` embarcado indexa e busca via `EmbedderRemoto`→WSGI do Django apontando na view real; shim `sem_fechamento_de_conexao` (mesmo cuidado do `Client` do Django) porque `request_started` fecha a conexão dentro do atomic do pytest-django)**
- [X] **T021** Teste Gemini: política positiva envia pelo app; política negativa bloqueia antes da rede; sem segredo em EpochDB/env/logs/traces **(`rag/tests/test_e2e_embed_gemini.py`, 3 testes com `httpx.AsyncClient` mockado no formato da API do Google: política `gemini` autorizada → view 200 `provedor=api` e a chamada gravada tem URL googleapis + `Authorization: Bearer <chave>` + o chunk no corpo, com `SecurityEvent` autorizado sem chave; `habilitado=False` → 403 `provedor_nao_autorizado` com **zero** chamadas e `SecurityEvent` negado; segredo fora de resposta, logs (`caplog` DEBUG), `os.environ`, `SecurityEvent.action/reason` — a chave só existe em `TenantRagConfig.embedding_api_key`)**
- [X] **T022** Configurações: modelo local/Gemini permitido, política efetiva e flags de RAG agente/departamento/empresa; empresa desabilitada por padrão **(`interface_no_code/views_config.py`: `_erro_politica_modelo` no POST recusa modelo de API cujo provedor a política nega [fail-closed, mensagem com `motivo`], `_modelos_bloqueados`/`politica_vigente` no GET e `_camadas_por_agente` p/ as flags; `config_rag.html`: card “Politica de processamento externo” (ativa/negada/ausente), `<option disabled>` + “(bloqueado pela politica)” e seção “Camadas de conhecimento” com badge `empresa: desabilitada`; `rag/recuperador.py`: **remove `CAMADAS_PADRAO`** — sem `rag_camadas` não há fallback p/ as 3 camadas (empresa default deny); testes `interface_no_code/tests/test_config_rag_politica.py` (9: GET com política/negada/ausente, POST openai fora-da-política não salva × autorizado salva, Gemini sem/negada política não salva, local sempre, flags por agente) + `rag/tests/test_camadas.py` +2 (sem camadas não consulta; com flag explícita consulta só a autorizada); regressões verdes: `test_configuracoes` 12, `test_rag_optin` 4, `test_live_status` 14)**
- [X] **T023** **[M06·P1]** Ligar flag `RAG_BACKEND=epochdb`: indexação e recuperação passam pela fachada; rollback por env, escopo de agente/sessão e fontes compartilhadas testados **(`rag/services/fachada_vetorial_epochdb.py`: adaptador do contrato `BaseVetorial` sobre `criar_backend_epochdb`, com namespaces iguais aos do `resolver_fontes_recuperacao` (`empresa`, `departamento:<id>`, `agente:<id>`), cache por (tenant, namespace) exposto como `fabrica_repositorio` do `RecuperadorRagEpochDB`, metadados com `escopo` **e** `tipo_escopo` + `chroma_id` preservado, e listagem/apagação por consulta-sentinela com `min_score=-1.0` (o SDK corta score<0) e teto `LIMITE_LISTAGEM`; `rag/backend_vetorial.py`: `MODULOS_MIGRACAO` fora de `MODULOS` p/ `RAG_BACKEND_VETORIAL=epochdb` continuar sendo erro, `obter_backend()` devolve a fachada validando o Protocol; `rag/recuperador.py`: item **sem** `score` não é cortado pelo threshold (EpochDB ranqueia sem pontuação pública); `rag/services/embedder_proxy.py`: `url_embed_interno()` canônico (base → `/internal/embed/`), reusado por `servidor_multitenant` e pela fachada, que **falha alto** com `RAG_EMBED_URL` vazio; `backend_epochdb`/`cliente_epochdb`: `buscar(..., min_score=)`; testes `rag/tests/test_fachada_vetorial_epochdb.py` (9: contrato, escrita/busca por departamento, união de camadas com isolamento de tenant e de agente, apagação por camada, rollback por env, `RAG_EMBED_URL` vazio acionável, recuperador de sessão lendo o que a fachada gravou + outra sessão/tenant sem acesso, itens sem score no threshold); regressões verdes: `test_backend_vetorial` 10, `test_camadas` 9, `test_fachada_imports` 4, `test_pgvector_backend` 7, `test_contrato_backend` 4+4, `test_backend_epochdb` 10, `test_embedder_remoto` 7, `test_servidor_multitenant` 19, `test_cliente_epochdb` 14, `test_escopo_epochdb` 10, `test_recuperador_epochdb` 2, `test_matriz_isolamento_epochdb` 4, `test_isolamento` 2+8, `test_ingestao` 5, `test_purge_tenant` 7, `test_e2e_embed_local` 3, `test_e2e_embed_gemini` 3, `test_configuracoes` 12, `test_config_rag_politica` 9, `test_rag_optin` 4, `test_live_status` 14) **
- [X] **T024** Avaliação com corpus versionado: Recall@k, MRR/nDCG, precisão de fontes e p95; proveniência/confiança do grafo; paridade antes de remover stores antigos
- [X] **T025** Auditoria/observabilidade por tenant/agente/sessão: decisão de política, fingerprint/modelo, IDs/fontes, scores, latência/status; redigir conteúdo sensível/segredos e mapear evidências normativas aplicáveis
- [X] **T026** Matriz de controles/evidências RAG para LGPD, PL 2338/2023 e norma ISO/IEC de IA/edição confirmada pela empresa; registrar requisito, teste/evidência, responsável e status, sem declarar certificação não obtida
- [X] **T023b** Gates + `makemigrations --check` (campos neo4j ainda existem até FASE 3)

## FASE 3: Remover Neo4j

- [X] **T030** Remapear `consulta_grafo` → `multi_hop`/KG EpochDB (teste antes)
- [X] **T031** Apagar `rag/neo4j.py`, `rag/cypher.py`, `rag/consulta_grafo.py`, `rag/indexacao_grafo.py`
- [X] **T032** Compose (`neo4j:` sai), settings (`NEO4J_*` sai), UI (`neo4j_*` sai) + migration de drop
- [X] **T033** `test_compose_portas.py`, `test_env_e_rede.py`, `test_rag_optin.py` re-apontados p/ fachada
- [X] **T033b** Gates + `validate_traceability.py --sync --inject` + validação exit 0

## FASE 4: Remover ChromaDB

- [X] **T040** `rag/backend_vetorial.py` reduzido/apagado; `CHROMA_DB_PATH` sai de settings; `data/chroma_db` ignorado removido
- [X] **T041** `pyproject.toml`: drop `chromadb`; `uv lock`; `uv sync`
- [X] **T041b** Gates

## FASE 5: Remover pgvector + fim da flag

- [X] **T050** Migration de drop de `rag_embeddings`; `makemigrations --check` limpo
- [X] **T051** Apagar `rag/base_vetorial_pgvector.py`; `RAG_BACKEND_VETORIAL` **e a flag transitória `RAG_BACKEND`** saem (fim de D-09/M06)
- [X] **T052** Imagem compose `postgres:16` (sem `pgvector/`); CI service/env; `.env.example`; testes de rag sem pgvector real
- [X] **T052b** Gates

## FASE 6: Produção pronta + docs (D4/M10/M13)

- [X] **T060** Compose: serviço `epochdb` na **mesma imagem do app** (`command: python manage.py epochdb_server`), volume `epochdb_data`, healthcheck `POST /stats` **com `start_period: 60s`** [M09·P2], restart policy, **só rede `backend`** (sem egress) + `depends_on` de app/celery
- [X] **T061** `scripts/smoke_release.sh`: + POST `/stats` ao EpochDB e ping `EPOCHDB_URL`
- [X] **T062** `docs/operacao.md`: backup **quiescido** (`stop` → `tar` → `start`, [M10·P2]) de `epochdb_data`, rollback por tag, retenção, purge LGPD
- [X] **T063** `AGENTS.md` (dívida → resolvida) + `docs/standards/qualidade-estatica.md` (remove menção a chromadb/neo4j no contexto)
- [X] **T064** Matriz: `--sync` + `--inject` + validação exit 0

## FASE 7: Gates finais (P3)

- [ ] **T070** ruff check + format + ratchet + django check + migrations + traceability
- [ ] **T071** **[M13·P3]** Suíte completa 1 arquivo/processo: zero `chromadb`/`neo4j`/`pgvector` em código de produção; 0 falhas; medir latência p95 do encode (2 hops)
- [ ] **T072** **[M12·P3]** `investigation.md` confere com o clone; checklist P0–P3 de `melhorias.md` fechado; `requirements.md` status Concluído; `progress.jsonl`; `AGENTS.md`
