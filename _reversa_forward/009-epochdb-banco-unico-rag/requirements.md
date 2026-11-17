# Requirements: EpochDB como banco único do RAG

> Identificador: `009-epochdb-banco-unico-rag`
> Data: `2026-10-07` (revisão de escopo e governança)
> Status: **Concluído** (2026-11-14) — T000–T064 entregues; T070/T071/T072 fechados
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

Substitui os três armazenamentos atuais do motor de RAG — ChromaDB, pgvector e Neo4j — por um único **EpochDB** operado como servidor HTTP para vetores e grafo. O app continua controlando autorização, geração de embeddings e extração/validação de triplas. O modelo local é o padrão; Gemini é opcional somente quando a política corporativa autorizar processamento externo. A recuperação é isolada por tenant, agente e sessão, com acesso a conhecimento de departamento/empresa explicitamente habilitado por agente. A feature mantém auditoria, governança, observabilidade e os gates de conformidade do Harness.

## 2. Contexto a partir do legado

A extração reversa `_reversa_sdd/` (2026-08) foi anterior à consolidação do armazenamento do RAG e **não cobre** ChromaDB/pgvector/Neo4j — as fontes abaixo são o estado atual do repositório, que funciona como legado desta feature.

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/` (arquitetura geral) | Não menciona chroma/pgvector/neo4j — lacuna da extração | 🔴 |
| `rag/README.md#Visao Geral` | Diagrama "ChromaDB (vetorial) + Neo4j (grafo) + LLM" | 🟢 |
| `pyproject.toml` (dependências) | `chromadb>=1.4.1`, `neo4j>=6.0.3`, `pgvector>=0.5` no build | 🟢 |
| `docker-compose.yml` (serviços) | Serviço `neo4j:5.26.9-community`; Postgres `pgvector/pgvector:pg16`; env `NEO4J_URI` em app/celery | 🟢 |
| `harness_base_pme/settings/base.py#RAG` | `RAG_HABILITADO` (default False), `RAG_BACKEND_VETORIAL`, `NEO4J_*`, `CHROMA_DB_PATH` | 🟢 |
| `rag/base_vetorial.py`, `rag/backend_vetorial.py`, `rag/base_vetorial_pgvector.py` | Abstração + dois backends vetoriais (chroma e pgvector) | 🟢 |
| `rag/config.py` | `NEO4J_*`, `CHROMA_DB_PATH`, `DIMENSAO_VETORIAL=1024`, `MODELO_EMBEDDINGS` | 🟢 |
| `rag/models.py#TenantRagConfig` | `modelo_embeddings`, `embedding_api_key`, `neo4j_habilitado/uri/username/...` por tenant | 🟢 |
| `rag/embeddings.py` | Escrita/busca de embeddings via fastembed local + 5 APIs de mercado | 🟢 |
| `AGENTS.md#Dívidas conhecidas` | chroma+pgvector+Neo4j → migração para EpochDB = **feature 009** | 🟢 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| PME (admin do tenant) | Consultar a base de conhecimento com segurança | Pergunta no chat recebe contexto só dos documentos da própria PME |
| DevOps / operador | Operar a plataforma com menos serviços de dados | Sobe o stack com um serviço de RAG (EpochDB) em vez de chroma+neo4j+extensão pgvector |
| Runtime do agente | Indexar e recuperar contexto durante a sessão | Sessão React com `RAG_HABILITADO=True` indexa chunk e recupera trechos em cada turno |
| Desenvolvedor | Manter os gates verdes | PR novo passa ruff, ratchet, migrations e a suíte sem depender de chroma/neo4j |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** O EpochDB é o **único** armazenamento do RAG (vetor + grafo + metadados); ChromaDB, pgvector e Neo4j são integralmente removidos (código, dependências, compose, settings, UI e testes). 🟢
   - Origem no legado: `rag/README.md#Visao Geral` + `AGENTS.md#Dívidas conhecidas`
   - Tipo: alterada
2. **RN-02:** Embeddings são gerados pelo app, solicitados pelo EpochDB através do mecanismo B2 (`POST /internal/embed`). O modelo local aprovado é o padrão. Gemini só pode ser selecionado se uma política corporativa explícita permitir o envio do conteúdo ao provedor; configuração do tenant/agente nunca sobrepõe uma negação corporativa. Segredos permanecem no vault/app, e o EpochDB não tem egress. O modelo, provedor, dimensão e versão/fingerprint do índice são validados juntos; mudança incompatível exige reindexação versionada antes de consulta. 🟢
   - Origem no legado: `rag/embeddings.py` (estado atual)
   - Tipo: alterada
3. **RN-03:** O isolamento multi-tenant por documentação é obrigatório e testado: nenhuma busca/indexação cruza tenant; a garantia provada hoje por `rag/tests/test_isolamento.py` permanece como falha de teste. 🟢
   - Origem no legado: `rag/tests/test_isolamento.py`
   - Tipo: mantida (invariante)
4. **RN-04:** O EpochDB roda como **servidor HTTP num processo único** (único escritor); app gunicorn e Celery conectam como clientes remotos. 🟡
   - Origem: decisão humana de 2026-10-02 (multi-processo exige escritor único)
   - Tipo: nova
5. **RN-05:** O opt-in `RAG_HABILITADO` continua governando a ativação do RAG: sem ele, o chat continua recusando recuperação. 🟢
   - Origem no legado: `harness_base_pme/settings/base.py#RAG_HABILITADO`
   - Tipo: mantida (invariante)
6. **RN-06:** Isolamento **de maior segurança** (D2, 2026-10-02) é em camadas: (a) instância EpochDB física dedicada por tenant (`tenant=` → `storage_dir/tenants/<id>`), (b) filtro lógico `tenant_id` obrigatório no metadata de toda escrita e query, (c) servidor na rede `backend` interna (`internal: true`, nenhuma porta publicada), (d) CLI. `X-Tenant` validado contra allowlist antes de rotear. 🟢
   - Origem: decisão humana de 2026-10-02
   - Tipo: nova
7. **RN-07:** A remoção dos stores antigos é **corte limpo** (D3, 2026-10-02): a plataforma ainda não tem tenants com dados reais indexados (demo, `RAG_HABILITADO` default False, `data/chroma_db` regenerável por reindexação via `RagDocumento` PENDING). Não se escreve migrador de dados chroma/pgvector/neo4j → EpochDB; o caminho de volta para conteúdo é reindexar os documentos. 🟢
   - Origem: decisão humana de 2026-10-02
   - Tipo: nova
8. **RN-08:** Cada agente mantém memória privada independente; memória de sessão é identificada por `tenant_id`, `agent_template_id` e `session_id` e nunca é recuperada por outra sessão/agente. Conhecimento compartilhado de departamento ou empresa é uma fonte separada, autorizada por configuração explícita do agente e sempre dentro do tenant. Acesso à empresa é negado por padrão. 🟢
9. **RN-09:** Postgres/Django permanece como fonte de verdade de documentos, escopos, permissões, política corporativa, auditoria e retenção. EpochDB mantém índices/projeções recuperáveis; ingestão, atualização, exclusão e purge devem reconciliar as duas camadas sem ampliar permissões. 🟢
10. **RN-10:** Extração de entidades e relações é um passo explícito do app, separado da geração de embeddings. O extrator local é o padrão; Gemini é opcional sob a mesma política corporativa de processamento externo. Triplas são validadas e armazenam referência de origem, versão do extrator e confiança; `auto_extract` do EpochDB permanece desligado até contrato e política serem verificados. 🟢

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Fachada de persistência do RAG aponta para EpochDB atrás da abstração já existente em `rag/` (protocolo/backend), sem vazar detalhe do EpochDB no restante do código | Must | Teste novo (escrito **antes** da implementação) prova que indexar e consultar passa pela fachada e que o app `rag` não importa `chromadb`/`neo4j` | 🟡 |
| RF-02 | EpochDB sobe como serviço HTTP dedicado no Compose, na **mesma imagem do app** via `python manage.py epochdb_server` (D-07); o stock `start_server` serve UM tenant, então o harness provê um **wrapper multi-tenant** (registry `tenant→instância` com `tenant=` físico, roteamento por header `X-Tenant` validado por allowlist via ORM); app e Celery usam cliente remoto com timeout; `EPOCHDB_URL` vazia = modo embarcado (dev/teste single-process) | Must | Teste novo (antes do código) valida contrato do cliente remoto (URL, erro quando servidor indisponível), roteamento por `X-Tenant`, modo embarcado e que cross-tenant na mesma consulta falha; `docker compose config` não referencia serviço inexistente | 🟢 |
| RF-09 (nova) | Purge LGPD de tenant no EpochDB pela **rota `POST /purge_tenant` do wrapper** (para a instância → remove `storage_dir/tenants/<id>/` → dropa do registry — o app nunca mexe em arquivos do serviço, M07); `limpar_retidos(tenant_id, ...)` usa essa rota | Must | Teste novo (antes do código): dois tenants indexam; purge do tenant A; B continua íntegro; rota idempotente (2ª chamada = sucesso) | 🟢 |
| RF-03 | ChromaDB removido por completo: dependência, `CHROMA_DB_PATH`, backend chroma e testes dedicados a ele | Must | Teste de regressão novo (antes da remoção) fixa que `chromadb` não aparece em `pyproject.toml`, settings nem imports do app `rag`; suíte existente de backend continua verde no backend remanescente | 🟢 |
| RF-04 | pgvector removido por completo: extensão/imagem `pgvector/pgvector:pg16`, backend pgvector e coluna vetorial do RAG (migrations Django correspondentes) | Must | Teste novo (antes da remoção) fixa ausência de `pgvector` em dependências e compose; `makemigrations --check` limpo após a migration de remoção | 🟢 |
| RF-05 | Neo4j removido por completo: serviço/env do compose, campos `TenantRagConfig.neo4j_*` (+ migration), UI de configuração, módulos `neo4j/cypher/consulta_grafo/indexacao_grafo` e testes de porta/env | Must | Teste novo (antes da remoção) fixa ausência de `NEO4J_*`/`neo4j` em settings, compose e modelos; UI de configurações não exibe campos neo4j | 🟢 |
| RF-06 | Embeddings B2 são gerados pelo app: modelo local padrão e Gemini como opção sujeita à política corporativa; nenhuma chave sai do vault/app. Indexação e query usam o mesmo modelo/configuração compatível e dimensão. | Must | Testes cobrem local, Gemini permitido, Gemini negado, segredo ausente do serviço/logs e rejeição de modelo/dimensão incompatível; troca de modelo exige índice versionado/reindexação | 🟢 |
| RF-07 | Documentação e configuração espelham a troca: `rag/README.md`, `docs/operacao.md`, `.env.example`, `AGENTS.md` (dívida 009 → resolvida) e `docs/standards/qualidade-estatica.md` | Must | `grep -ri "chroma\|neo4j\|pgvector"` fora de históricos/logs não encontra referência operacional; matriz de rastreabilidade re-sincronizada (`--sync` + `--inject` + validação exit 0) | 🟢 |
| RF-08 | Todos os gates de PR seguem verdes **e a feature nasce pronta para produção** (D4, 2026-10-02): serviço `epochdb` com healthcheck (`POST /stats`) e volume, `scripts/smoke_release.sh` estendido (build → migrate → health → estáticos → chat → ping EpochDB), `docs/operacao.md` com backup/restore do volume `epochdb_data` e rollback | Must | Por mudança: `ruff check`, `ruff format --check`, `lint_ratchet`, `makemigrations --check`, `django check` e suíte (1 arquivo/processo) sem nova falha; smoke_release valida `EPOCHDB_URL`; compose sem service neo4j e sem imagem pgvector | 🟢 |
| RF-10 | Recuperação compõe memória privada do agente/sessão com fontes compartilhadas explicitamente permitidas (departamento/empresa); filtros de escopo são aplicados no servidor e não confiados ao cliente. | Must | Matriz de testes com dois tenants, dois agentes e duas sessões prova isolamento; acesso department/company só ocorre com flag explícita; payload de escopo forjado não vaza dados | 🟢 |
| RF-11 | Um serviço de política resolve o uso externo de Gemini antes de embedding ou extração de grafo; política corporativa negativa bloqueia mesmo com configuração local do tenant/agente. | Must | Testes de precedência permitem/negam por política, não enviam conteúdo ao provedor quando negado e geram evento de auditoria da decisão | 🟢 |
| RF-12 | Indexação de chunks e triplas preserva proveniência, versão de modelo/extrator, timestamps, confiança e vínculo ao documento/escopo; recuperação devolve fontes citáveis e sinais para avaliação. | Must | Testes verificam proveniência end-to-end, atualização/exclusão sincronizada e avaliação offline de relevância/Recall@k e nDCG/MRR em consultas representativas | 🟢 |
| RF-13 | Auditoria e observabilidade cobrem ingestão, recuperação vetorial/grafo, filtros aplicados, política/modelo, latência, resultados e falhas sem registrar segredos ou conteúdo sensível em spans/logs comuns. | Must | Trace correlacionado por tenant/agente/sessão/documento; métricas de latência p50/p95, falha, cobertura e qualidade; testes garantem redação de segredo/conteúdo | 🟢 |
| RF-14 | Controles de acesso, uso de modelo externo, retenção/expurgo, proveniência e avaliação do RAG têm matriz de rastreabilidade para LGPD, PL 2338/2023 e norma ISO/IEC de IA adotada pela empresa. | Must | Cada controle tem requisito, evidência/teste, responsável e status; nenhuma declaração de certificação é inferida apenas da implementação técnica | 🟢 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Segurança | Isolamento por tenant no EpochDB deve ser tão forte quanto o atual (filtro obrigatório em toda consulta) | Invariante RN-03; `rag/tests/test_isolamento.py` prova vazamento como falha | 🟢 |
| Segurança | Nenhuma credencial de tenant em log ou variável de ambiente do servidor EpochDB | Padrão do projeto (`.env`/`.vault/` fora do git); vault já usa path por tenant | 🟢 |
| Segurança | Servidor EpochDB nunca publica porta no host; somente a rede `backend` interna (`internal: true`) o alcança; `X-Tenant` validado contra allowlist antes de rotear | Invariante já presente no compose (só o app publica porta) e em `test_compose_portas.py` | 🟢 |
| Segurança | Credenciais de provedores **nunca** chegam ao EpochDB, logs ou headers; chamadas Gemini passam pelo app somente após autorização corporativa | Segredos ficam no vault/app; política externa é fail-closed | 🟢 |
| Segurança | **Egress inalterada**: só `app`/`celery`/`beat` na rede `frontend`; o serviço EpochDB fica somente em `backend` (`internal: true`) | Invariante `docker-compose.yml:255-263` (F12); teste de redes do CI preservado | 🟢 |
| Segurança/Governança | Gemini só processa conteúdo se a política corporativa estiver habilitada e a configuração efetiva do tenant/agente for compatível; negação é fail-closed e auditada | Política de empresa prevalece sobre configuração inferior; app é o único componente com egress | 🟢 |
| Isolamento | Toda memória privada é particionada por tenant/agente/sessão; fontes compartilhadas têm escopo próprio e autorização explícita por agente, com empresa desabilitada por padrão | `AgentSession`, `AgentTemplate.rag_camadas`, isolamento físico por tenant e filtro lógico obrigatório | 🟢 |
| Precisão | Modelo de embedding e dimensão do índice são versionados; busca usa configuração idêntica à indexação. Triplas têm origem/confiança e não são aceitas sem validação | Evita comparar vetores incompatíveis e relações sem evidência rastreável | 🟢 |
| Auditoria/Observabilidade | Eventos de RAG registram identidade de tenant/agente/sessão, decisão de política, versão dos modelos, fontes/IDs, scores, duração e resultado; prompts, conteúdo sensível e credenciais não entram em logs genéricos | LGPD, PL 2338/2023 e controles de observabilidade já existentes | 🟢 |
| Conformidade | Evidências dos controles RAG são rastreáveis a LGPD, PL 2338/2023 e à norma ISO/IEC de IA selecionada pela empresa; implementação não equivale, por si só, a certificação | Requer análise de aplicabilidade e revisão responsável de compliance | 🟢 |
| Retenção | Exclusão/retensão cobre documentos, chunks, vetores, triplas e memórias privadas; purge por tenant mantém isolamento e fornece resultado auditável | RN-09; `limpar_retidos(tenant_id, ...)` e RF-09 | 🟢 |
| Desempenho | Recuperação via cliente remoto adiciona no máximo uma chamada HTTP local por turno de RAG (sem chamadas em cascata por chunk) | RN-04: cliente único, operação em lote | 🟡 |
| Confiabilidade | Servidor EpochDB fora do ar com `RAG_HABILITADO=True` gera erro tratado e mensagem amigável no chat (retry transitório), sem derrubar a sessão | Padrão de retry 503/429/500 do `react_loop` | 🟡 |
| Operacional | O stack de produção não depende mais de `neo4j`, `chromadb` nem extensão `pgvector`; build da imagem enxuta | Dívida atual: `chromadb`+pgvector+Neo4j no build (`AGENTS.md`) | 🟢 |
| CI/CD | Pipeline não precisa mais da imagem `pgvector/pgvector:pg16` para os testes de RAG | `docs/standards/cicd.md#Testes RAG/pgvector` | 🟢 |
| Compatibilidade | Rollback é por reversão de git + migrations inversas (nada de formato binário proprietary no caminho de escrita sem migração de teste) | Decisão de dado registrada na Lacuna L-01 | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Indexar e consultar com isolamento por tenant
  Dado um EpochDB no ar e dois tenants com documentos distintos
  Quando o tenant A indexa um documento e o tenant B consulta por termo dele
  Então a busca de B não retorna nenhum chunk de A
  E a busca de A retorna o chunk recém-indexado

Cenário: Sessões e agentes não compartilham memória privada
  Dado dois agentes e duas sessões do mesmo tenant com memórias privadas diferentes
  Quando cada sessão executa uma recuperação
  Então recebe apenas a memória privada do seu agente e sessão
  E nenhuma memória privada da outra sessão aparece nos resultados

Cenário: Fontes compartilhadas são opt-in por agente
  Dado um documento de departamento e outro de empresa
  Quando o agente tem somente acesso ao departamento habilitado
  Então pode recuperar o documento do departamento
  E não pode recuperar o documento da empresa
  Quando o acesso à empresa é habilitado explicitamente para esse agente
  Então a recuperação pode incluir o documento da empresa dentro do mesmo tenant

Cenário: Gemini respeita a política corporativa
  Dado que a política corporativa bloqueia processamento externo
  Quando tenant ou agente seleciona Gemini para embedding ou extração de grafo
  Então a operação é negada antes do envio de conteúdo
  E a decisão fica auditada sem registrar conteúdo ou chave

Cenário: Modelo e índice são compatíveis
  Dado um índice criado com modelo e dimensão versionados
  Quando a configuração de query aponta para outro modelo ou dimensão incompatível
  Então a recuperação falha de forma explícita até a reindexação aprovada

Cenário: Grafo preserva evidência
  Dado uma relação extraída de um documento
  Quando ela é indexada e recuperada pelo EpochDB
  Então a relação mantém documento/chunk de origem, versão do extrator e confiança

Cenário: Purge LGPD de um tenant não toca outro
  Dado tenant A e tenant B com memórias no servidor EpochDB
  Quando o purge do tenant A é executado
  Então o diretório físico de A é removido e as memórias de A somem
  E as memórias de B continuam acessíveis

Cenário: Embeddings B2 — modelo local padrão e Gemini governado
  Dado o serviço EpochDB no ar e o modelo local selecionado
  Quando o serviço precisa embutir um texto
  Então ele chama POST /internal/embed no app e recebe um vetor compatível com o índice
  E nenhuma credencial chega ao serviço EpochDB
  E para usar Gemini a política corporativa precisa autorizar antes do envio
  E o serviço não alcança a internet (rede backend interna)

Cenário: Servidor isolado por instância física de tenant
  Dado uma requisição com X-Tenant de B atingindo o wrapper multi-tenant
  Quando B tenta consultar com um filtro forjado de A
  Então a instância de B não contém dados de A e retorna vazio
  E a instância de A nunca foi carregada

Cenário: Runtime usa o servidor remoto
  Dado EPOCHDB_URL apontando para o serviço EpochDB no Compose
  Quando a sessão do agente indexa e recupera contexto com RAG_HABILITADO=True
  Então as operações passam pela fachada do app rag e chegam ao servidor via HTTP
  E nenhum código do app importa chromadb ou neo4j

Cenário: Boot do stack sem os serviços antigos
  Dado o docker-compose sem serviço neo4j e sem imagem pgvector
  Quando o stack sobe (migrate one-shot + app + celery + epochdb)
  Então o healthcheck responde 200 e o chat autenticado responde

Cenário: Servidor EpochDB indisponível
  Dado RAG_HABILITADO=True e o servidor EpochDB parado
  Quando o usuário envia mensagem que exigiria recuperação
  Então a sessão não quebra e o usuário vê mensagem amigável com opção de tentar novamente

Cenário: RAG desligado continua desligado
  Dado RAG_HABILITADO ausente (default False)
  Quando o chat recebe uma mensagem
  Então nenhuma recuperação é tentada (comportamento atual preservado)

Cenário: Regressão de dependências removidas
  Dado o repositório pós-feature
  Quando se varre pyproject, settings e compose por chromadb/pgvector/neo4j
  Então não há ocorrência fora de docs históricas
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 Fachada EpochDB | Must | Base de todo o resto; test-first define o contrato |
| RF-02 Servidor remoto | Must | Decisão humana: escritor único em ambiente multi-processo |
| RF-03 Remoção chroma | Must | Dívida declarada em AGENTS.md (build enxuto) |
| RF-04 Remoção pgvector | Must | Dívida declarada; imagem de CI e extensão saem do caminho |
| RF-05 Remoção neo4j | Must | Dívida declarada; serviço mais pesado do stack de dados |
| RF-06 Embeddings B2 (proxy) | Must | Decisão humana 2026-10-03: duas vias mantidas, chave/egress no app |
| RF-07 Docs | Must | Sem docs a dívida "volta" em leitura futura |
| RF-08 Gates verdes | Must | Exigência de PR do projeto |
| RF-09 Purge LGPD | Must | Sem purge, não pode entrar em produção (D4) |
| RF-10 Escopo agente/sessão + compartilhamento opt-in | Must | Evita vazamento entre contextos privados e compartilhados |
| RF-11 Política Gemini fail-closed | Must | Processamento externo só com permissão corporativa explícita |
| RF-12 Proveniência e avaliação de recuperação | Must | Precisão e evidência são requisitos operacionais |
| RF-13 Auditoria e observabilidade | Must | Necessário para governança, investigação e conformidade |
| RF-14 Rastreabilidade normativa | Must | Permite comprovar controles aplicáveis sem alegar certificação não obtida |
| RNF desempenho (1 HTTP/turno) | Should | Importante mas não bloqueia a troca |
| RNF rollback por git+migrations | Should | Suficiente com corte limpo (D3) enquanto não há dado de produção |

## 9. Esclarecimentos

### Sessão 2026-10-02

- **D1 (Embeddings BYOK):** mantêm-se **duas vias** — default local gerenciado pelo EpochDB; BYOK (`openai:`/`google:`) habilitável pelo super admin no setup, com instância dedicada por tenant e chave capturada no `__init__` do embedder (verificado em `engine.py:1241-1244`).
- **D2 (Isolamento):** escolhido o modelo **de maior segurança** — instância física por tenant (`tenant=` → `tenants/<id>`) + filtro lógico `tenant_id` obrigatório + rede interna sem porta publicada + `X-Tenant` validado.
- **D3 (Dado existente):** **corte limpo**, sem migrador. Justificativa: plataforma em fase demo (`RAG_HABILITADO` default False, tenant "Empresa Demo" sem chave LLM, `data/chroma_db` vazio/regenerável); escrever um exportador chroma+pgvector+neo4j → EpochDB seria código de uso único e alto risco; o caminho de retorno é **reindexar** (`RagDocumento` PENDING → pipeline de indexação). Rever se surgir tenant real com base (aí cabe um migrador dedicado).
- **D4 (Produção):** feature nasce pronta para produção — healthcheck, smoke_release estendido, backup/restore do volume `epochdb_data` em `docs/operacao.md`.

### Sessão 2026-10-03 (rev — `melhorias.md`)

- **D1 revisada → B2 (embedder proxy):** o mecanismo "EpochDB embute sozinho" foi descartado — a API upstream é text-in (F13) e embutir no serviço tiraria a chave BYOK do vault e daria egress ao `epochdb` (F12), quebrando a invariante "só app/worker/beat têm egress". As **duas vias** (fastembed local + BYOK) permanecem, calculadas pelo app em `rag/embeddings.py` via `POST /internal/embed`.
- **Melhorias M01–M13** aprovadas com prioridades P0–P3 em `melhorias.md` (spike de instalação, contrato de rotas corrigido, purge por rota, flag de rollback `RAG_BACKEND`, guarda de modo embarcado, backup quiescido, batch).

### Sessão 2026-10-07 (decisão de escopo e governança)

- BM25S/BM25 está fora do escopo desta feature; a prioridade é concluir a substituição ChromaDB/pgvector/Neo4j por EpochDB.
- Modelo local aprovado é o default tanto para embeddings quanto para extração de entidades/relações. Gemini é a única opção externa considerada nesta feature e depende de permissão corporativa explícita; tenant/agente não pode sobrepor bloqueio da empresa. Chaves permanecem no vault/app e o EpochDB não recebe egress.
- A recuperação privada deve ser isolada por `tenant_id` + agente + sessão. RAG de departamento e empresa é conhecimento compartilhado com autorização explícita por agente; acesso à empresa começa desabilitado.
- Postgres/Django permanece fonte de verdade para documentos, permissões, política, auditoria e retenção; EpochDB guarda índices/projeções de busca. Cada embedding e tripla precisa de modelo/origem versionados para permitir reindexação, avaliação e rastreabilidade.
- A decisão substitui a configuração anterior de BYOK genérico/OpenAI/Google por modelo local + Gemini governado para o escopo desta feature. Não implica certificação automática de conformidade: os controles devem ser verificados contra os requisitos aplicáveis de LGPD, PL 2338/2023 e ISO de IA adotada pela empresa.
- Para a matriz normativa, ISO/IEC 42001 e ISO/IEC 23894 são candidatas a validar com a empresa; a norma, edição, escopo e eventual objetivo de certificação ainda precisam de confirmação.

## 10. Lacunas

- 🔴 **L-03:** confirmar compatibilidade de dimensão, disponibilidade e licenciamento do modelo local de embeddings e do modelo Gemini escolhido; mudanças de dimensão precisam de reindexação versionada.
- 🔴 **L-04:** identificar a fonte autoritativa da política corporativa que permite/bloqueia Gemini e como sua versão/aprovação será auditada; o modelo atual de `Tenant`/`GovernanceLevel` não apresenta essa política para RAG.
- 🔴 **L-05:** validar suporte real do EpochDB para filtros compostos, persistência/proveniência de triplas, exclusão por escopo e recuperação por sessão; não presumir que o SLM interno satisfaça os requisitos sem spike/teste.
- 🔴 **L-06:** confirmar a norma ISO/IEC de IA e edição aplicáveis, bem como se o objetivo é alinhamento de controles ou certificação formal.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-10-02 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-11-14 | Status Concluído — T000–T064 entregues; T070/T071/T072 fechados (ruff/format/ratchet/migrations/traceability verdes; suíte sem chromadb/neo4j/pgvector; checklist P0–P3 marcado) | codificação |
