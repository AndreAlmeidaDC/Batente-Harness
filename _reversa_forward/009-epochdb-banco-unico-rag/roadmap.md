# Roadmap: EpochDB como banco único do RAG

> Identificador: `009-epochdb-banco-unico-rag`
> Data: `2026-10-07` (revisão de escopo e governança)
> Requirements: `_reversa_forward/009-epochdb-banco-unico-rag/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

O RAG hoje usa três stores distintos — Chroma (vetores), pgvector (vetores) e Neo4j (grafo) — com código duplicado entre `rag/base_vetorial.py`, `rag/base_vetorial_pgvector.py` e `rag/neo4j.py`. A feature substitui os três por **EpochDB** (motor único: HNSW em RAM + Parquet em disco + grafo de triplas), servido como processo HTTP único dedicado no Compose. Como o `ThreadingEpochDBServer` de fábrica é single-tenant e sem autenticação, o harness provém um **wrapper multi-tenant** próprio (`EpochDBMultiTenantServer`): roteia por header `X-Tenant` validado, criando uma instância física por tenant (`storage_dir/tenants/<id>`, `tenant=<id>`), em camadas com filtro lógico `tenant_id` e rede `backend` interna. App e Celery consomem via cliente remoto (`RemoteEpochDB` + header) atrás da fachada única `rag/services/backend_epochdb.py`. O dado existente é **descartado** (corte limpo, D3) — reindexação de `RagDocumento` é o caminho de volta. A feature nasce pronta para produção (D4): serviço com healthcheck, smoke_release estendido e backup do volume documentado.

## 2. Princípios aplicados

> `.reversa/principles.md` não existe neste projeto; aplicam-se os princípios obrigatórios de `docs/standards/python.md` e as invariantes de `AGENTS.md` (tabela de garantias).

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Fachada única por conceito (§5 python.md: "um registry, um bridge, um serviço por conceito") | Um único backend de recuperação (`rag/services/`), zero import de `chromadb`/`neo4j`/`pgvector` fora dele — garantido por teste de leak (T002) | respeita |
| Multi-tenant: "toda query/lista escopada por tenant" (§5 python.md) | Filtro lógico obrigatório + instância física por tenant + `X-Tenant` validado (D2/RN-06) | respeita |
| Baixo acoplamento: depender de abstrações (§2 python.md) | Runtime depende do Protocol `BackendRAG` (`rag/contracts.py`), não do EpochDB concreto | respeita |
| Segurança (§ global AGENTS.md) | Servidor sem porta publicada, rede interna; credenciais não chegam ao EpochDB; Gemini é bloqueado sem autorização corporativa (RF-11) | respeita |
| Sem `except Exception: pass` (§8 python.md) | Erros do servidor remoto viram `ServidorIndisponivel` com log e retry em `rag/services/` | respeita |
| CI: gates obrigatórios (§cicd.md) | RF-08: lint/format/ratchet/migrations/traceability/suíte por fase | respeita |

Nenhum conflito com princípio existente (não há `principles.md` próprio).

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | EpochDB é o **único** storage do RAG (vetor + grafo + memória); chroma, pgvector e Neo4j saem por completo (código, serviço, imagem, tabela, UI) | Elimina 3 stacks sobrepostas e ~metade do código de `rag/`; motor único com WAL ACID e KG por triplas | Manter os 3 stores; trocar só o grafo; adotar Qdrant+Kuzu (continuaria 2 stores) | 🟢 (decisão do usuário, requirements §9) |
| D-02 | Embeddings **B2 — embedder proxy**: local aprovado por padrão; Gemini somente após decisão positiva da política corporativa. `RemoteEmbedder`/`EmbedderDireto` chama o resolvedor do app via `POST /internal/embed`; modelo, dimensão e fingerprint são vinculados ao índice | Egress e segredos permanecem no app; tenant/agente não contornam política; troca incompatível exige reindexação versionada | BYOK genérico sem política; embedding/key/egress no EpochDB | 🟢 (decisão do usuário 2026-10-07; contrato técnico a validar em T008/T020) |
| D-03 | Isolamento em camadas: instância física por tenant + filtro lógico obrigatório por tenant/agente/sessão + flags de autorização para fontes de departamento/empresa (empresa default deny) + rede/header validados | Isola dados privados de agentes/sessões sem impedir compartilhamento explícito e auditável | Uma namespace indiferenciada por tenant ou permissão baseada em filtro enviado pelo cliente | 🟢 (decisão do usuário 2026-10-07; suporte de filtro composto a validar em T014) |
| D-04 | **Corte limpo** dos dados: sem migrador chroma/pgvector/neo4j → EpochDB; retorno = reindexar `RagDocumento` PENDING | Plataforma em demo: `RAG_HABILITADO` default `False`, tenant "Empresa Demo" sem chave LLM, `data/chroma_db` regenerável; migrador seria código de uso único e alto risco | Exportador 3→1 (custo/benefício negativo, risco de corrupção) | 🟢 (decisão do usuário, requirements §9/D3) |
| D-05 | Servidor HTTP com **wrapper multi-tenant próprio** em vez do `start_server` de fábrica | O servidor de fábrica serve UM `db` (sem roteamento, sem auth); wrapper resolve `X-Tenant` → registry → `EpochDB(tenants/<t>, tenant=<t>)` sob lock | Vários processos embutidos (índice RAM não compartilha, gunicorn multiprocess); um db compartilhado com filtro só lógico | 🟢 (comportamento verificado em `epochdb/api/server.py`) |
| D-06 | Processo servidor único como único escritor; embedder injetado antes do primeiro encode; dimensão e fingerprint explícitos por índice, sem assumir 1024 como universal | Previne vetores incompatíveis; mudança de modelo/dimensão exige índice novo e reindexação controlada | Recalcular vetor sem versionar ou consultar índices de dimensões/modelos misturados | 🟡 (contrato upstream e dimensões dos modelos a validar em T004/T020) |
| D-07 | **Distribuição**: `epochdb` como **biblioteca no `pyproject.toml`** (uv) + **processo do servidor separado na MESMA imagem do app**, invocado por **management command** `python manage.py epochdb_server` (serviço no compose). Não é Django app novo, não é entrada em `DATABASES`. Modo duplo: `EPOCHDB_URL` setada → cliente remoto (prod/CI); vazia → **modo embutido** (dev/teste single-process) | Compartilha allowlist via ORM (`Tenant`) sem duplicar credenciais; 1 imagem, 0 Dockerfile extra; modo embutido mantém testes rápidos sem rede e dev sem Docker | Servidor em imagem separada (2 builds, allowlist duplicada); app Django nova (sem domínio próprio — violaria "um app = um domínio"); backend `DATABASES` (EpochDB não é driver Django) | 🟢 |
| D-08 | **`auto_extract=False` fixo** no `EpochDB.__init__`; extração de triplas (KG) vem **do app** via `metadata.triples` no `/remember` | `auto_extract=True` exige chave LLM no serviço (`extraction_model`/`EPOCHDB_EXTRACTION_MODEL`, F11) — segredo + egress no lugar errado | Auto-extract no serviço (quebra B2); KG desligado (perde o substituto do Neo4j) | 🟢 (F11) |
| D-09 | **Flag transitória `RAG_BACKEND=epochdb\|chroma`** ativa das FASEs 2 a 5; removida na FASE 5 (T051) | Rollback instantâneo da troca por env em vez de git revert + migrations; diminui atrito operacional | Swap seco num único commit (sem volta barata) | 🟢 (melhorias M06) |
| D-10 | Memória privada escopada por agente/sessão; RAG compartilhado de departamento/empresa configurado explicitamente em cada agente, empresa desabilitada por padrão | Preserva independência entre agentes e sessões, com compartilhamento governado | Acesso implícito a todas as fontes do tenant | 🟢 (decisão do usuário 2026-10-07) |
| D-11 | Postgres/Django é fonte de verdade de documentos, permissões, política, auditoria e retenção; EpochDB guarda projeções de busca reconstruíveis; controles mapeados a LGPD, PL e ISO/IEC adotada sem alegar certificação | Mantém governança fora do mecanismo de busca e evidência auditável | Usar o índice como autoridade de permissões ou conformidade | 🟢 (decisão do usuário 2026-10-07; norma/edição a confirmar) |

## 4. Premissas e lacunas

- L-01 (dado existente) e L-02 (embeddings) foram resolvidas nas decisões D-03/D-04 e D-02.
- Permanecem abertas: disponibilidade/licença/dimensão dos modelos locais e Gemini; origem/versionamento da política corporativa; suporte real do EpochDB a filtro composto, exclusão por escopo e proveniência; ISO/IEC e edição adotadas pela empresa. Ver L-03 a L-06 em `requirements.md`.
- A política deve operar fail-closed e nenhum tenant/agente pode elevar permissão corporativa. Esses contratos são requisito de implementação, não premissa de que o app já os fornece.

## 5. Delta arquitetural

> O `_reversa_sdd/architecture.md` não modela o app `rag/` (extração anterior à Fase de migração) — os componentes abaixo são citados pelos arquivos legados reais, conforme §2 do `requirements.md`. Livro de origem: `AGENTS.md` (tabela RAG local).

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| Fachada de recuperação | `rag/services/backend_epochdb.py` (novo) | componente-novo | Único ponto que fala com EpochDB; implementa Protocol `BackendRAG` |
| Protocol/contrato | `rag/contracts.py` (novo) | contrato-novo | `BackendRAG` + `ServidorIndisponivel`/`TenantDesconhecido` |
| Servidor multi-tenant | `rag/services/servidor_multitenant.py` (novo) | componente-novo | Wrapper `X-Tenant` → registry de instâncias físicas |
| Backend croma | `rag/backend_vetorial.py`, `rag/base_vetorial.py` | componente-extinto | Apagado/reduzido ao Protocol; `CHROMA_DB_PATH` sai de settings |
| Backend pgvector | `rag/base_vetorial_pgvector.py` | componente-extinto | Apagado; `RAG_BACKEND_VETORIAL` aposentado; tabela `rag_embeddings` dropada |
| Backend grafo | `rag/neo4j.py`, `rag/cypher.py` | componente-extinto | Substituído pelo KG/`multi_hop` do EpochDB |
| Retrieval híbrido | `rag/consulta_grafo.py` | regra-alterada | Consulta de grafo remapeada para `multi_hop` (Fase 3, T030) |
| Indexação grafo | `rag/indexacao_grafo.py` | componente-extinto | Indexação de triplas passa ao EpochDB |
| Embeddings | `rag/embeddings.py` | regra-alterada | Modelo local padrão + Gemini condicionado à política; endpoint interno `POST /internal/embed`; modelo/dimensão/fingerprint versionados |
| Extração do grafo | `rag/` (serviço novo) | componente-novo | Extrator separado do embedder, local padrão/Gemini governado; triplas validadas com origem, confiança e versão |
| Embedder proxy | `rag/services/embedder_proxy.py` (novo: `RemoteEmbedder`/`EmbedderDireto`) | componente-novo | Injetado em cada instância do epochdb; chama o app p/ embutir — chave e egress nunca no serviço |
| Endpoint interno | `rag/views_internal.py` + `rag/urls.py` (novo: `/internal/embed/`) | contrato-novo | View fina → `rag/embeddings.gerar_embeddings(tenant=...)`; token `RAG_EMBED_TOKEN` opcional |
| Endpoint purga | wrapper `POST /purge_tenant` (novo) | contrato-novo | Para instância → rm `tenants/<id>` → dropa registry (M07) |
| Compose | `docker-compose.yml` | contrato-alterado | Serviços `neo4j`/`pgvector` removidos; serviço `epochdb` **adicionado na mesma imagem do app** com `command: python manage.py epochdb_server`, volume `epochdb_data`, healthcheck `POST /stats` com `start_period: 60s` (M09), **só rede `backend`** (sem egress — F12) |
| Settings | `harness_base_pme/settings/base.py` | regra-alterada | `NEO4J_*`, `CHROMA_DB_PATH` → `EPOCHDB_URL`/`EPOCHDB_STORAGE_DIR`/`EPOCHDB_TIMEOUT`/`EPOCHDB_TOKEN`, `RAG_EMBED_URL`/`RAG_EMBED_TOKEN` (B2) + flag transitória `RAG_BACKEND` (D-09); URL vazia = modo embarcado |
| CI | `.github/workflows/ci.yml` | contrato-alterado | Job `test` sem service `pgvector`; env `POSTGRES_*` simplificada |
| UI configurações | `interface_no_code/views_config.py` (campos RAG) | contrato-alterado | Modelo local/Gemini permitido, política efetiva e flags de camada por agente; empresa opt-in; campos `neo4j_*` removidos |

## 6. Delta no modelo de dados

- Resumo: Postgres mantém documentos e fonte de verdade de permissões/política/auditoria/retenção; remove `rag_embeddings` e campos `neo4j_*`; EpochDB recebe índices/projeções isoladas por tenant/agente/sessão. Revisar configuração para não permitir Gemini sem política corporativa; registrar fingerprints e dimensão por índice. Campos de memória/compartilhamento necessários devem ser definidos com migration e exclusão LGPD coberta.
- Detalhe completo em: `_reversa_forward/009-epochdb-banco-unico-rag/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| EpochDB HTTP (serviço interno `epochdb`) | HTTP | `_reversa_forward/009-epochdb-banco-unico-rag/interfaces/epochdb-http.md` |
| `POST /internal/embed` (app, embedder proxy B2) | HTTP | `_reversa_forward/009-epochdb-banco-unico-rag/interfaces/embed-internal.md` |

Nenhum contrato HTTP público da plataforma muda: `/health/`, `/chat/<id>/ajax/` etc. permanecem iguais.

## 8. Plano de migração

Corte limpo (D-04) — sem migração de dado entre stores:

1. Publicar fachada + servidor multi-tenant por trás de flag (`EPOCHDB_URL` opcional) — testes verdes sem tocar no chroma.
2. Repontuar indexação/recuperação ao EpochDB (Fases 0–2 do `actions.md`); indexar zero em paralelo (RAG off).
3. Apagar Neo4j → Chroma → pgvector em ordem decrescente de acoplamento (Fases 3–5), com `makemigrations` do drop de `rag_embeddings`/`neo4j_*`.
4. Recorte de CI/compose/imagem (sem `pgvector/pgvector:pg16`, sem `neo4j`).
5. Corte final: apagar `data/chroma_db` local (regenerável); tenants reais, se surgirem, reindexam de `RagDocumento` PENDING.
6. Rollback = **flag `RAG_BACKEND` (D-09)** durante as FASEs 2→5 (1 env flip); após a FASE 5, git revert + migration reversa + reindex (documentado em `docs/operacao.md`).

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| EpochDB jovem (24⭐, API pode mudar) | alto | média | Fachada única (D-01), pin de versão, contract tests T004/T010, plano B = fork/vendor; injeção via `instancia._embedder` verificada no T000 (F13) |
| Instalação falhar em cp314 (wheels hnswlib/pyarrow/z3-solver) | alto | média | **Spike T000/M01 antes de qualquer código**; se falhar → pin de versão ou fork com wheel próprio |
| Latência de 2 hops no encode (epochdb → app → modelo) | médio | alta | Batch (`/remember_batch`, M11), lote ≤ 64, timeout 30s, medir p95 em T071; `EmbedderDireto` p/ dev/teste sem HTTP |
| Acoplamento ao atributo interno `engine._embedder` | médio | baixa | T000 prova injeção; contract test detecta mudança em upgrade do pin |
| Filtro `tenant_id` esquecido em novo código | alto | média | Instância física por tenant (D-03) torna vazamento impossível mesmo sem filtro; teste de vazamento como falha (`rag/tests/test_isolamento.py`) |
| RAM: HNSW do serviço + fastembed no app em máquina 8GB | médio | média | `workers=1` do serviço; modelo local ONNX leve já é o status quo do app; medir em T022/T071 |
| Consumo de disco do Parquet/WAL | baixo | baixa | Volume `epochdb_data` monitorado; retenção via purge (RF-09/M07) |
| Suíte inteira quebrar ao remover pgvector | médio | alta | Remoção em fases com gates por fase; flag `RAG_BACKEND` dá rollback por env (D-09) |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]` (T000–T072)
- [ ] Melhorias P0–P3 de `melhorias.md` com Definição de Pronto cumprida
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] `ruff check` + `ruff format --check` + `lint_ratchet` + `makemigrations --check` + `manage.py check` + `validate_traceability.py` verdes
- [ ] Suíte completa 1 arquivo/processo sem falha; zero ocorrência de `chromadb`/`neo4j`/`pgvector` em código de produção
- [ ] `scripts/smoke_release.sh` validando `/health/` + `POST /stats` do EpochDB
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-10-03 | Versão inicial gerada por `/reversa-plan` (decisões D-01..D-06 vindas de requirements §9) | reversa |
| 2026-10-03 | D-02 revista para **B2 embedder proxy**; D-07 distribuição; D-08 auto_extract; D-09 flag de rollback; +M01–M13 (`melhorias.md`) | reversa |
