# Plan — EpochDB como banco único do RAG

> Feature: `009-epochdb-banco-unico-rag`
> Base: `requirements.md` + `melhorias.md` (M01–M13) + decisões de governança de 2026-10-07
> Data: `2026-10-07` (revisão de escopo, isolamento e política de modelos)

---

## Estratégia Técnica

### Princípios Norteadores
1. **TDD por fase**: cada RF tem teste novo escrito ANTES do código; suíte existente só pode verde → verde
2. **Corte limpo, sem migrador** (D3): demo sem tenants reais; retorno por reindexação; zero script de migração de dado entre os 3 stores e o EpochDB
3. **Fachada única**: nenhum módulo fora de `rag/services/` importa `epochdb`, `chromadb`, `neo4j` ou `pgvector`
4. **Menos serviços no build**: chroma/neo4j/pgvector saem do compose; a imagem final é mais enxuta; CI sem service `pgvector`
5. **Rastreabilidade constante**: `traceability_matrix.md` re-sincronizada a cada fase que cria/apaga `.py`
6. **Menor privilégio**: cada recuperação exige tenant/agente/sessão; fontes de departamento e empresa são opt-in por agente, empresa negada por padrão
7. **Modelo governado**: local como padrão; Gemini só após autorização corporativa fail-closed, sempre pelo app e com decisão auditável
8. **Precisão demonstrada**: preservar origem de chunks/triplas e medir recuperação antes de remover os backends antigos

### Stack Decidido
- **Python 3.14 / Django 5.x** (já existente)
- **`epochdb` (MIT, pip)** — motor único: HNSW RAM + Parquet disco + WAL ACID + KG por triplas; deps core (`numpy`, `pyarrow`, `hnswlib`, `z3-solver`, `intervaltree`, `pint`) — extra `[embeddings]` **não** usado sob B2
- **Servidor HTTP** com wrapper multi-tenant próprio (`ThreadingEpochDBServer` do EpochDB é single-tenant; o harness provê roteamento por `X-Tenant`)
- **Embeddings (B2/M04)**: EpochDB solicita embeddings ao app via `POST /internal/embed`; modelo local é padrão e Gemini só é habilitado por política corporativa. O serviço não recebe chaves nem egress.
- **Extração de grafo**: etapa separada no app, local por padrão e Gemini opcional sob a mesma política; validar triplas, registrar origem/confiança/modelo e manter `auto_extract=False` até contrato do upstream ser comprovado.
- **Modelo/dimensão**: registrar provedor, modelo, dimensão e fingerprint por índice; bloquear consulta incompatível e exigir reindexação versionada quando houver troca.
- **Escopos**: memória privada isolada por agente/sessão; RAG de departamento e empresa é indexado separadamente e opt-in por agente; empresa negada por padrão.
- **Sem BM25S/BM25** nesta feature; foco em vetores e grafo no EpochDB.
- **Corte de dados limpo**: apagar `data/chroma_db`, dropar o serviço neo4j, dropar tabela `rag_embeddings` via migration; reindexação é o caminho de volta
- **Flag transitória `RAG_BACKEND`** (D-09/M06) das FASEs 2→5 para rollback por env

### Instalação e distribuição (definição D5/D-07)

| Pergunta | Definição |
|----------|-----------|
| É "nativo" (embarcado na app)? | **Não em produção.** O motor roda num **processo próprio** (service no Compose) porque gunicorn (workers) e Celery são múltiplos processos — ninguém pode dividir um índice HNSW em RAM sem corromper. Em **dev/teste** há modo embutido opcional (in-process, single-process) quando `EPOCHDB_URL` está vazia. |
| É um Django app novo? | **Não.** Não tem domínio próprio (domínio de recuperação = app `rag` — "um app = um domínio", §1 python.md). O código (fachada, cliente, wrapper, management command) vive em `rag/services/` + `rag/management/commands/epochdb_server.py`. |
| É configuração de "banco de dados"? | **Não é entrada em `DATABASES`** — EpochDB não é driver Django/SQL. É serviço de infraestrutura como postgres/redis, configurado por env: `EPOCHDB_URL`, `EPOCHDB_STORAGE_DIR`, `EPOCHDB_TIMEOUT`, `EPOCHDB_TOKEN`, `RAG_EMBED_URL`, `RAG_EMBED_TOKEN`, `RAG_BACKEND` (transitória). Política de provedor externo é configuração de governança persistida e auditada; não pode ser contornada por env de tenant/agente. |
| Como é instalado? | `uv`/`pyproject.toml`: `epochdb` vira dependência do projeto (p/ cliente + servidor + testes) — **T000/M01 valida wheels em cp314 antes de tudo**; `uv lock` atualizado. |
| Como é distribuído? | **Mesma imagem Docker do app** (sem Dockerfile novo): Compose define o serviço `epochdb` com `command: python manage.py epochdb_server`, volume `epochdb_data`, healthcheck `POST /stats` com `start_period: 60s` (M09), **só rede `backend`** (sem egress — M04/F12). Allowlist de tenants carregada via ORM (`multi_tenant.Tenant`) — mesma env do app. |
| Modos de operação | **1. Remoto** (`EPOCHDB_URL` setada — prod/CI): `RemoteEpochDB` + header `X-Tenant`. **2. Embarcado** (`EPOCHDB_URL` vazia — dev/teste): instâncias locais em `EPOCHDB_STORAGE_DIR` (default `data/epochdb/`); **recusa com erro** se `workers > 1` (gunicorn) **ou** se o processo for Celery worker real (M08). Testes usam modo embarcado com `tmp_path` (zero rede). |

---

## Arquitetura alvo (C4 simplificado)

```
┌───────────────────────────────────────────────────────────────────┐
│  host                                                              │
│  rede `backend` (internal: true, SEM egress)                       │
│                                                                    │
│  serviço `epochdb` (manage.py epochdb_server)                      │
│    EpochDBMultiTenantServer · registry tenant→instância            │
│    tenants/<id>/ (isolamento físico) · embedder INJETADO           │
│         │                              ▲                            │
│         │ 1. POST /query|/remember     │ 2. POST /internal/embed   │
│         │   {X-Tenant, text}           │   {tenant, textos}        │
│         ▼                              │                            │
│  app (gunicorn) ── rag/services/backend_epochdb (cliente)          │
│  celery ────────── rag/views_internal ─ rag/embeddings.py          │
│                    (modelo local | Gemini governado)               │
│                                                                    │
│  rede `frontend` (egress): SÓ app/celery/beat ──► provedores LLM   │
│  postgres/redis ◄── ORM Django (RagDocumento, RagChunk, config)    │
└───────────────────────────────────────────────────────────────────┘
```

**Separação de responsabilidades (o "porquê"):**
- **Control plane (Postgres/Django)**: `RagDocumento`, `RagChunk`, permissões por agente/camada, política corporativa, configuração efetiva de modelos, auditoria e retenção. É fonte de verdade; EpochDB guarda índices/projeções reconstruíveis.
- **Data plane (EpochDB)**: vetores, grafo de entidades/triplas e memória indexável. Registros incluem `tenant_id`, escopo e origem; memória privada também inclui `agent_template_id` e `session_id`. A fachada em `rag/services/` é a ÚNICA fronteira.
- **Loop de embeddings (B2)**: EpochDB solicita embedding ao app (`RemoteEmbedder` → `POST /internal/embed`). Local é padrão; Gemini exige decisão positiva da política antes do envio. Chaves e egress ficam no app; o modo embarcado usa o mesmo resolvedor de política.
- **Extração de grafo**: passo independente de embedding, executado/validado no app; triplas preservam documento/chunk de origem, versão do extrator e confiança antes de serem enviadas como `metadata.triples`.
- **Memória do agente**: histórico/checkpoint curto continua em Postgres/LangGraph. Memória privada recuperável é isolada por agente e sessão; fatos privados de longo prazo podem ser indexados sob escopo do agente, sem incorporar histórico de outra sessão automaticamente. Fontes compartilhadas passam por autorização por camada.
- **Por que servidor e não embutido?** Gunicorn multiprocess + Celery = vários processos não podem dividir um índice em RAM; um processo servidor é o único escritor e o único dono do índice quente (RN-04).
- **Por que wrapper próprio e não o `start_server` de fábrica?** O servidor de fábrica faz bind de `db` único (single-tenant, sem auth). Para multi-tenant com isolamento físico + filtro lógico, o harness subclasse o handler: resolve `X-Tenant` → instância do registry (`EpochDB(storage_dir/tenants/<t>, tenant=<t>)`) → delega a chamada; tenant desconhecido na allowlist ⇒ erro. Rotas próprias do wrapper: `/purge_tenant` (M07) e `/health`.

---

## Decisões registradas (o "porquê" de cada uma)

| # | Decisão | Porquê | Alternativa descartada |
|---|---------|--------|------------------------|
| D1 | Embeddings locais por padrão; Gemini externo opcional somente com política corporativa autorizadora | Privacidade e previsibilidade são default; configuração inferior não pode liberar processamento externo | BYOK genérico sem política ou chamada externa sem decisão auditável |
| D2 | Isolamento em camadas: físico por tenant, lógico por tenant/agente/sessão, autorização explícita das camadas compartilhadas, rede e header validado | LGPD/PL 2338: falha de filtro não pode cruzar empresas, agentes ou sessões; compartilhamento deve ser intencional | Namespace por tenant que misture histórico e fontes com permissões implícitas |
| D3 | Corte limpo, sem migrador de dados | Demo sem tenants reais, `RAG_HABILITADO` off por default, dado regenerável por reindex; migrador seria código de uso único e alto risco | Escrever exportador chroma+pgvector+neo4j→epochdb: custo/benefício negativo |
| D4 | Produção pronta desde o dia 1 | Serviço + healthcheck + smoke_release + backup documentados já; só falta o volume `epochdb_data` | "Parte dev agora, prod depois" já foi a causa de dívidas anteriores |
| D5 | Distribuição: lib `epochdb` no projeto + servidor na **mesma imagem** via `manage.py epochdb_server`; modo duplo remoto/embarcado (`EPOCHDB_URL`) | 1 imagem, allowlist via ORM sem credencial nova, testes sem rede; server próprio é único escritor | App Django nova (sem domínio); imagem de serviço separada (2 builds); backend em `DATABASES` (EpochDB não é driver Django); só-embarcado (quebra com multiprocess) |
| D6 | B2 continua para embeddings, com modelo local padrão e Gemini governado; extração de grafo é separada e validada pelo app; `auto_extract=False` | Mantém segredo/egress sob controle do app e permite negar e auditar processamento externo | BYOK genérico sem política; EpochDB com chave/egress; triplas automáticas sem proveniência |
| D8 | Memória privada é escopada por agente/sessão; RAG de departamento/empresa é compartilhado somente por flags do agente, empresa negada por padrão | Permite fontes comuns sem compartilhar histórico ou memória privada | Um namespace que mistura todos os agentes e sessões do tenant |
| D9 | Postgres/Django é fonte de verdade para permissões, política, documentos, auditoria e retenção; EpochDB mantém índices reconstruíveis | Preserva controle transacional e permite reindexação/expurgo governado | Usar o índice EpochDB como única fonte de autorização ou auditoria |

---

## Fases de Execução (cada fase = testes → código → gates)

### FASE 0: Spike + fachada + contrato (bloqueante para tudo)
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| **Spike instalação (M01)** | T000 | `uv add epochdb` em cp314: wheels de hnswlib/pyarrow/z3-solver/intervaltree/pint + prova de injeção `instancia._embedder = fake` (F13) | — |
| **Fix suíte vermelha (M03)** | T000b | `test_env_e_rede.py` verde + `EPOCHDB_*`/`RAG_EMBED_*`/`RAG_BACKEND` no `.env.example` | — |
| Protocol de contrato | T001 | `rag/contracts.py`: Protocol `BackendRAG` + exceções | T000 |
| Teste de leak de import | T002 | `rag/tests/test_fachada_imports.py`: só `rag/services/` importa `epochdb`/`chromadb`/`neo4j`/`pgvector` | T001 |
| Implementar fachada EpochDB | T003 | `rag/services/backend_epochdb.py` com seletor de modo (remoto/embarcado), ingestão via `/remember_batch` (M11) + cabeçalho TRACE | T002 |
| Teste de contrato (2 modos) | T004 | `rag/tests/test_contrato_backend.py`: escrita+busca embarcado (`tmp_path`) e remoto (falso servidor); validar dimensão/fingerprint do índice | T003 |
| **Embedder proxy — teste (M04)** | T005 | `rag/tests/test_embedder_remoto.py`: falso app responde `/internal/embed` → `EmbedderRemoto.encode` devolve vetor na dimensão configurada; modelo incompatível falha; token inválido → 403 | T004 |
| **Endpoint interno (M04)** | T006 | `rag/views_internal.py` + rota `/internal/embed/`: view fina → `rag/embeddings.gerar_embeddings(tenant=...)`; token `RAG_EMBED_TOKEN` | T005 |
| **Injeção no servidor (M04/M05)** | T007 | `epochdb_server` injeta `RemoteEmbedder`/`EmbedderDireto` por instância antes do primeiro encode; `auto_extract=False`; recebe triplas validadas via `metadata.triples` | T006 |
| Resolver de política e modelos | T008 | Testar resolução fail-closed local/Gemini, autorização corporativa, segredo no vault/app e fingerprint de modelo/dimensão; política negada não chama rede | T005 |
| Contrato de extração de grafo | T009 | Extrator separado do embedder: validar triplas, confiança, origem de chunk/documento e versão do modelo; testar extrator local e Gemini governado | T008 |

**Critério de saída**: contrato remoto/embarcado passa; modelo local funciona; Gemini é permitido/bloqueado antes de qualquer envio; triplas preservam evidência; zero leak de import e suíte base verde.

### FASE 1: Servidor multi-tenant
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Test do wrapper | T010 | `rag/tests/test_servidor_multitenant.py`: `X-Tenant` roteia p/ instância certa; tenant fora da allowlist → erro; cross-tenant retorna vazio mesmo sem filtro explícito | T003 |
| Wrapper `EpochDBMultiTenantServer` | T011 | Subclasse/handler que resolve `X-Tenant`→registry→delega; allowlist via ORM; cria `EpochDB(tenants/<id>, tenant=<id>)` sob lock; **`POST /purge_tenant`** (M07: para instância → rm dir → dropa registry) e `GET /health` | T010 |
| Teste de purga por tenant | T011b | `rag/tests/test_purge_tenant.py`: 2 tenants → purge A → B íntegro, A vazio (idempotente) | T011 |
| Test do cliente remoto | T012 | Falso servidor (porta arbitrária) → `RemoteEpochDB` com header `X-Tenant`, timeout, erro quando fora | T011 |
| Healthcheck | T013 | `POST /stats` + `GET /health`; teste de disponibilidade | T011 |
| Isolamento de agente/sessão e camadas | T014 | Matriz com dois tenants, dois agentes e duas sessões: memória privada não cruza; departamento/empresa exigem flags por agente; empresa default deny e escopo forjado falha | T011 |

**Critério de saída**: isolamento físico por tenant e lógico por agente/sessão; tentativa de forjar escopo falha; nenhum acesso implícito à empresa; healthcheck responde.

### FASE 2: Embeddings B2 + liga da flag (D1/D-02/D-09)
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Teste end-to-end de embeddings | T020 | `/internal/embed` com modelo local: indexação e consulta geram vetores compatíveis com fingerprint do índice | T006, T008 |
| Política Gemini no proxy | T021 | Gemini mockado: política permite e app envia; política nega e nenhuma chamada ocorre; segredo ausente de env do EpochDB/logs/traces | T020 |
| UI/admin de modelo, política e escopo | T022 | Configurar modelo local/Gemini permitido e flags agente/departamento/empresa; exibir política efetiva; empresa inicia desabilitada | T021, T014 |
| **Ligar flag `RAG_BACKEND=epochdb` (D-09/M06)** | T023 | Indexação + recuperação usam fachada EpochDB; testar rollback por env, escopo por agente/sessão e autorização de fontes compartilhadas | T022 |
| Avaliação de recuperação e proveniência | T024 | Corpus versionado de consultas esperadas; medir Recall@k, MRR/nDCG, precisão de fontes e p95; validar grafo com origem/confiança e comparar com backends atuais | T009, T014, T023 |
| Auditoria e observabilidade do RAG | T025 | Trace por tenant/agente/sessão registra decisão de política, modelos/fingerprints, fontes/IDs, scores, latência e status; conteúdo sensível/segredos redigidos | T024 |
| Matriz de evidências normativas | T026 | Mapear controles RAG para LGPD, PL 2338/2023 e norma ISO/IEC de IA/edição confirmada pela empresa; vincular requisito, evidência/teste, responsável e status sem alegar certificação | T025 |

**Critério de saída**: local e Gemini governado geram vetores compatíveis; compartilhamento segue flags; thresholds de qualidade aprovados antes da remoção dos backends; auditoria e observabilidade cobrem o ciclo.

### FASE 3: Remover Neo4j (grau mais alto do composto)
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Remapear `consulta_grafo` | T030 | Retrieval passa a usar `multi_hop`/KG EpochDB; testar contrato, proveniência, isolamento e qualidade antes de remover Neo4j | T009, T024 |
| Remover módulos | T031 | `rag/neo4j.py`, `rag/cypher.py`, `rag/consulta_grafo.py`, `rag/indexacao_grafo.py` → apagar ou aposentar com stub deprecated | T030 |
| Compose + settings + UI | T032 | Serviço `neo4j:`, `NEO4J_*` envs, `TenantRagConfig.neo4j_*` (migration), campos na UI de configurações | T031 |
| Testes viram | T033 | `test_compose_portas.py`, `test_env_e_rede.py`, `test_rag_optin.py`: fachada EpochDB, política, escopo e trace preservados | T032, T025 |

### FASE 4: Remover ChromaDB
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Remover backend chroma | T040 | `rag/backend_vetorial.py`, `rag/base_vetorial.py` reduzido ao Protocol/ABC; `CHROMA_DB_PATH` sai de settings | T003 |
| Dependência | T041 | `pyproject.toml`: drop `chromadb`; `uv lock` atualiza | T040 |

### FASE 5: Remover pgvector
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Migration de drop | T050 | Dropa `rag_embeddings` (coluna vector) e campos RAG vector; `makemigrations --check` limpo | T031 |
| Backend pgvector | T051 | Apagar `rag/base_vetorial_pgvector.py`; `RAG_BACKEND_VETORIAL` **e a flag transitória `RAG_BACKEND`** deixam de existir (fim da transição D-09/M06) | T050 |
| Imagem/compose/CI | T052 | `pgvector/pgvector:pg16` → `postgres:16`; CI service/env atualizados; `.env.example` refletido | T051 |

### FASE 6: Produção pronta + docs (D4)
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Compose `epochdb` service | T060 | Serviço com build, `EPOCHDB_VOLUME`, healthcheck `POST /stats` **com `start_period: 60s` (M09)**, restart policy, **só rede backend**, `depends_on` app/celery | T013 |
| Smoke release | T061 | `scripts/smoke_release.sh`: build → migrate → health → estáticos → chat autenticado → POST /stats no EpochDB | T060 |
| `docs/operacao.md` | T062 | Backup **quiescido** do volume `epochdb_data` (`stop` → `tar` → `start`, M10), rollback por tag, retenção pós-upgrade, purge LGPD | T061 |
| `AGENTS.md`/`qualidade-estatica.md` | T063 | Dívida chroma+pgvector+neo4j → resolvida nesta feature | T062 |
| Matriz | T064 | `--sync` + `--inject` + validação exit 0 (arquivos novos e removidos) | T063 |

### FASE 7: Gates finais
| Ação | ID | Descrição | Dep. |
|------|----|-----------|------|
| Gates locais | T070 | ruff check + format, ratchet, makemigrations check, django check, validate_traceability exit 0 | T064 |
| Suíte completa | T071 | 1 arquivo/processo: zero referência a chroma/neo4j/pgvector em código de produção e testes restantes verdes | T070 |

---

## Riscos e Mitigações

| Risco | Mitigação |
|-------|-----------|
| EpochDB jovem (24⭐) pode mudar API | Fachada única (RF-01); pin de versão; contract tests; injeção `_embedder` provada no T000; plano B = fork/vendor |
| Wheels cp314 indisponíveis (hnswlib/pyarrow/z3-solver) | **T000/M01 antes de qualquer código**; fallback: pin antigo ou wheel próprio |
| Latência de 2 hops no encode (epochdb→app→modelo) | `/remember_batch` (M11), lote ≤ 64, timeout 30s, medir p95 em T071; `EmbedderDireto` sem HTTP em dev/teste |
| Gemini habilitado fora da política | Resolver fail-closed no app; configuração tenant/agente não sobrepõe a política corporativa; nenhuma chamada externa quando negado |
| `model=None` → `ValueError` no 1º encode | Injeção obrigatória do embedder antes de servir (T007) + healthcheck `/stats` |
| Servidor travar 1 tenant | Rede interna + healthcheck `start_period: 60s` (M09); restart policy; per-tenant instância no mesmo processo |
| Dois processos em modo embarcado corromper índice | Guarda T003/M08: recusa em gunicorn multiprocess **e** Celery worker real |
| Consumir RAM demais em máquina 8GB | Avaliar o modelo local no perfil real do app; HNSW único no serviço (`workers=1`); medir em T024/T071 |
