# Requisitos — Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_sdd/personas.md`

**Data:** 2026-11-30
**Feature:** 012-atualizacao-epochdb
**Estágio:** requirements

---

## 1. Contexto

O Harness Base PME utiliza o EpochDB como banco único do RAG (feature 009 concluída), substituindo ChromaDB + pgvector + Neo4j. A versão atual é `epochdb==1.11.2` (pin exato em `pyproject.toml:49` e `uv.lock`). A versão mais recente disponível no PyPI é `1.14.2` (release 18/11/2026), com 3 versões intermediárias (1.12.0, 1.13.0, 1.14.1) que introduzem breaking changes na API pública, novos endpoints, parâmetros de query, namespaces aninhados, wildcard de namespaces e mudança de profundidade no `entity_graph`.

Fonte: `_reversa_sdd/prd.md#1-visao-geral`, `_reversa_sdd/ideation.md#1-problema-raiz`

---

## 2. Objetivo

Atualizar o EpochDB da versão 1.11.2 para 1.14.2, garantindo que não haja regressão de funcionalidade, isolamento multi-tenant, purge LGPD, memória agêntica CoALA e integração com o serviço `epochdb` no docker-compose.

Fonte: `_reversa_sdd/prd.md#1-visao-geral`

---

## 3. Escopo (IN)

| Item | Detalhe | Fonte |
|------|---------|-------|
| Atualização de versão | `pyproject.toml`: `epochdb==1.11.2` → `epochdb==1.14.2` | `_reversa_sdd/prd.md#21-escopo-in` |
| Lockfile | `uv.lock`: re-run `uv lock` e `uv lock --check` | `_reversa_sdd/prd.md#21-escopo-in` |
| Arquivos de import direto | `rag/services/backend_epochdb.py`, `rag/services/servidor_multitenant.py`, `memoria_agentica/services/epoch_adapter.py`, `rag/tests/test_contrato_epochdb_upstream.py` | `_reversa_sdd/prd.md#21-escopo-in` |
| Cliente remoto | `rag/services/cliente_epochdb.py` — novos endpoints e retry | `_reversa_sdd/prd.md#21-escopo-in` |
| Fachada vetorial | `rag/services/fachada_vetorial_epochdb.py` — novos parâmetros de query | `_reversa_sdd/prd.md#21-escopo-in` |
| Recuperador | `rag/services/recuperador_epochdb.py` — cold-tier BM25, `MAX_QUERY_K` | `_reversa_sdd/prd.md#21-escopo-in` |
| Grafo | `rag/services/grafo_epochdb.py` — `entity_graph` profundidade 1–10 hops | `_reversa_sdd/prd.md#21-escopo-in` |
| Servidor multi-tenant | `rag/services/servidor_multitenant.py` — namespaces aninhados, wildcard `*`/`all`, allowlist ORM | `_reversa_sdd/prd.md#21-escopo-in` |
| Adaptador de memória | `memoria_agentica/services/epoch_adapter.py` — novos métodos e `entity_graph` | `_reversa_sdd/prd.md#21-escopo-in` |
| Testes dependentes | ~26 arquivos em `rag/tests/` e `memoria_agentica/tests/` — atualizar e adicionar regressão | `_reversa_sdd/prd.md#21-escopo-in` |
| Configuração | `.env.example`, `.env.producao` — novas variáveis de ambiente do EpochDB 1.14.2 | `_reversa_sdd/prd.md#21-escopo-in` |
| Docker/Compose | `docker-compose.yml` — serviço `epochdb` continua na mesma imagem, porta 8001, rede `backend` | `_reversa_sdd/prd.md#21-escopo-in` |
| Dockerfile | Verificar instalação de novas dependências transitórias (ex: `gliner>=0.2.0`) | `_reversa_sdd/prd.md#21-escopo-in` |
| Scripts de release | `scripts/smoke_release.sh`, `scripts/setup_leigo.sh` — validar EpochDB no release | `_reversa_sdd/prd.md#21-escopo-in` |
| Testes de rede/ambiente | `harness_base_pme/tests/test_env_e_rede.py`, `test_compose_portas.py` — validar serviço `epochdb` | `_reversa_sdd/prd.md#21-escopo-in` |
| Governança/Compliance | `observabilidade/compliance.py` — purge best-effort no EpochDB (LGPD) | `_reversa_sdd/prd.md#21-escopo-in` |

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Mudança de banco RAG (ex: voltar para ChromaDB/pgvector/Neo4j) | Já removido na feature 009; seria retrocesso arquitetural |
| Atualização para versão intermediária (ex: 1.12.0) | Adiaria a adoção da versão mais recente e suas correções críticas |
| Suporte a replicas/sharding ativo-ativo | Requer infraestrutura adicional; não é objetivo desta versão |
| Novos modelos de embedding/extração próprios (0.6b, 0.8B) | Opcional; pode ser avaliado em versão futura |
| Interface Studio UI do EpochDB | Não faz parte do Harness Base PME (o EpochDB é usado como biblioteca/serviço interno) |

Fonte: `_reversa_sdd/prd.md#22-escopo-out`

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação | Fonte | Confiança |
|----|-----------|----------------------|-------|-----------|
| RF-01 | O projeto deve usar `epochdb==1.14.2` | `pyproject.toml` e `uv.lock` refletem a versão 1.14.2 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-02 | O contrato público do EpochDB deve ser respeitado | `test_contrato_epochdb_upstream.py` passa com a API 1.14.2 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟡 |
| RF-03 | O repositório RAG sobre EpochDB deve funcionar | `test_backend_epochdb.py` passa em modo embarcado | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-04 | A fachada vetorial deve indexar e buscar chunks | `test_fachada_vetorial_epochdb.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-05 | O recuperador deve orquestrar busca vetorial e de grafo | `test_recuperador_epochdb.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-06 | O grafo deve consultar via `multi_hop`/KG | `test_grafo_epochdb.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-07 | O servidor multi-tenant deve rotear por `X-Tenant` | `test_servidor_multitenant.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-08 | O cliente remoto deve fazer retry em 503/429 | `test_cliente_epochdb.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-09 | O adaptador de memória deve mapear CoALA → EpochDB | `test_epoch_adapter.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-10 | O purge LGPD deve funcionar no EpochDB | `test_governanca_retencao.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-11 | O isolamento por tenant/namespace deve ser mantido | `test_isolamento_tenant.py`, `test_matriz_isolamento_epochdb.py` passam | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟡 |
| RF-12 | O comando `epochdb_server` deve subir | `test_comando_epochdb_server.py` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-13 | O serviço `epochdb` no compose deve passar no healthcheck | `curl -f http://localhost:8001/health` retorna 200 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-14 | O smoke de release deve validar EpochDB | `scripts/smoke_release.sh` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |

---

## 6. Requisitos Não-Funcionais

| ID | Requisito | Detalhe | Fonte | Confiança |
|----|-----------|---------|-------|-----------|
| RNF-01 | Sem regressão de isolamento multi-tenant | Nenhum vazio de dados entre tenants | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-02 | Modo embarcado deve funcionar em dev/teste | `EPOCHDB_URL` vazio, `tmp_path`, sem serviço externo | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-03 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q`, `makemigrations --check` | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-04 | Sem nova migration gerada | O upgrade do EpochDB não deve criar migrations Django | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-05 | Sem segredos hardcoded | Chaves e tokens continuam no Vault/.env | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-06 | Timeout de fan-out limitado | `COORDINATOR_QUERY_TIMEOUT` / `COORDINATOR_GRAPH_TIMEOUT` default 12s | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |

---

## 7. Métricas de Sucesso

- Todos os ~26 arquivos de teste em `rag/tests/` e `memoria_agentica/tests/` passam (100% verde).
- `makemigrations --check` limpo.
- `ruff check .` e `ruff format --check` limpos.
- Serviço `epochdb` no docker-compose sobe e passa no healthcheck.
- Smoke de release (`scripts/smoke_release.sh`) valida build → migrate → health → estáticos → chat autenticado.
- Sem regressão de isolamento por tenant/namespace no RAG e na memória agêntica.

Fonte: `_reversa_sdd/prd.md#5-metricas-de-sucesso`

---

## 8. Não-Objetivos

- Não implementar suporte a replicas/sharding ativo-ativo (pode ser versão futura).
- Não adotar novos modelos de embedding/extração próprios (opcional, versão futura).
- Não criar interface Studio UI do EpochDB.
- Não alterar o contrato de persistência RAG (BaseVetorial, RepositorioRagEpochDB continuam com a mesma interface externa).

Fonte: `_reversa_sdd/prd.md#6-nao-objetivos`

---

## 9. Premissas 🟡 (validar com o usuário)

- O formato de armazenamento em disco do EpochDB 1.14.2 é compatível com o volume `epochdb_data` existente. 🟡
- As dependências transitórias do EpochDB 1.14.2 não entram em conflito com outras dependências do projeto. 🟡
- O `EpochDBMultiTenantServer` (wrapper próprio) continua funcionando com namespaces aninhados e wildcard `*`/`all` sem reescrita completa. 🟡

Fonte: `_reversa_sdd/prd.md#7-premisas`

---

## 10. Validações de Dúvidas (resolvidas)

| # | Dúvida | Resposta obtida | Ação |
|---|--------|-----------------|------|
| 1 | API pública do EpochDB 1.14.2 tem breaking changes? | **Sim, risco elevado.** Salto de linha 11.x → 1.14.x pode mudar assinaturas de métodos, parâmetros de filtro/escopo e nomes de módulos. | Revisar `CHANGELOG.md`, `docs/api/epochdb.md`, `docs/api/overview.md`, `docs/api/remote-client.md` e `tests/test_api_v1.py` antes de tocar nos 4 arquivos de import direto. |
| 2 | Formato de armazenamento em disco mudou? | **Risco de incompatibilidade.** Hot tier e cold tier podem ter estruturas de ficheiros, índices ou metadados não retrocompatíveis. | Fazer snapshot/cópia de segurança do diretório de dados antes do upgrade e testar abertura em ambiente isolado com os mesmos dados. Consultar `docs/guide/tiered-storage.md` e `epochdb/storage/` (`hot_tier.py`, `cold_tier.py`, `skill_index.py`). |
| 3 | `EpochDBMultiTenantServer` com namespaces aninhados/wildcard? | **Ponto crítico de isolamento.** Alterações na interpretação de filtros de privacidade podem abrir ou bloquear acessos indevidamente. | Verificar como `EpochDBMultiTenantServer` (camada sobre `epochdb/api/server.py` e `epochdb/api/db.py`) normaliza e valida namespaces aninhados/wildcards antes de passar consultas ao motor. Comparar com `tests/test_bugfixes_privacy_filters.py`. |

---

## 11. Componentes Afetados (decomposição por módulo)

| Componente | Arquivo principal | Spec SDD | Score | Prioridade |
|------------|-------------------|----------|-------|------------|
| Servidor multi-tenant | `rag/services/servidor_multitenant.py` | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 1 |
| Backend EpochDB | `rag/services/backend_epochdb.py` | `_reversa_sdd/sdd/01-backend_epochdb.md` | 71 | 2 |
| Cliente remoto | `rag/services/cliente_epochdb.py` | `_reversa_sdd/sdd/02-cliente_epochdb.md` | 65 | 3 |
| Recuperador | `rag/services/recuperador_epochdb.py` | `_reversa_sdd/sdd/05-recuperador_epochdb.md` | 63 | 4 |
| Grafo | `rag/services/grafo_epochdb.py` | `_reversa_sdd/sdd/06-grafo_epochdb.md` | 57 | 5 |
| Fachada vetorial | `rag/services/fachada_vetorial_epochdb.py` | `_reversa_sdd/sdd/04-fachada_vetorial_epochdb.md` | 56 | 6 |
| Adaptador de memória | `memoria_agentica/services/epoch_adapter.py` | `_reversa_sdd/sdd/07-epoch_adapter.md` | 51 | 7 |
| Contrato de testes | `rag/tests/test_contrato_epochdb_upstream.py` | `_reversa_sdd/sdd/08-contrato_testes.md` | 48 | 8 |

Fonte: `_reversa_sdd/sdd/`

---

## 12. Personas Impactadas

| Pessoa | Papel | Jornada | Fonte |
|--------|-------|---------|-------|
| Desenvolvedor Backend | Apps `rag/` e `memoria_agentica/` | 7 passos | `_reversa_sdd/personas.md#pessoa-1` |
| DevOps/Infra | Compose, Dockerfile, pyproject, uv.lock, smoke release | 6 passos | `_reversa_sdd/personas.md#pessoa-2` |
| QA | Testes, isolamento multi-tenant, gates de CI | 5 passos | `_reversa_sdd/personas.md#pessoa-3` |

---

---
Gerado por /reversa-new (reversa-requirements) em 2026-11-30