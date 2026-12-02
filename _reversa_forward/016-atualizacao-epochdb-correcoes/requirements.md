# Requisitos — Correções da auditoria da feature 012 (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_sdd/personas.md`, `_reversa_forward/012-atualizacao-epochdb/audit/requirements-audit.md`, `_reversa_forward/012-atualizacao-epochdb/audit/cross-check.md`

**Data:** 2026-12-02  
**Feature:** 016-atualizacao-epochdb-correcoes  
**Feature-base:** 012-atualizacao-epochdb  
**Estágio:** requirements  

---

## 1. Contexto

O Harness Base PME utiliza o EpochDB como banco único do RAG (feature 009 concluída), substituindo ChromaDB + pgvector + Neo4j. A versão atual é `epochdb==1.11.2` (pin exato em `pyproject.toml` e `uv.lock`). A versão mais recente disponível no PyPI é `1.14.2` (release 18/11/2026), com 3 versões intermediárias (1.12.0, 1.13.0, 1.14.1) que introduzem breaking changes na API pública, novos endpoints, parâmetros de query, namespaces aninhados, wildcard de namespaces e mudança de profundidade no `entity_graph`.

Este requirements.md é a correção das pendências apontadas na auditoria de qualidade textual e na cross-check da feature 012, sem alterar o escopo funcional da atualização do EpochDB.

Fonte: `_reversa_sdd/prd.md#1-visao-geral`, `_reversa_forward/012-atualizacao-epochdb/audit/requirements-audit.md`, `_reversa_forward/012-atualizacao-epochdb/audit/cross-check.md`

---

## 2. Objetivo

Aplicar as correções da auditoria da feature 012 ao documento de requisitos da atualização do EpochDB 1.11.2 → 1.14.2:

1. Padronizar a nomenclatura do servidor multi-tenant (único termo técnico `EpochDBMultiTenantServer`).
2. Remover menções a arquivos específicos de implementação como solução implícita (pyproject.toml, uv.lock, backend_epochdb.py, servidor_multitenant.py, etc.).
3. Adicionar cenários Gherkin (Given/When/Then) para os requisitos críticos (RF-01 a RF-05, RF-11).
4. Incluir ação dedicada para o comando `epochdb_server` (RF-12).
5. Ajustar o status do T006 (marcado [X] mas com nota 🔴 não aplicável) — mover para escopo fora (OUT) com justificativa.
6. Atualizar o T012 (código já tem wildcard/namespaces aninhados implementados, mas o planejamento dizia "não nesta feature") — reconciliar planejamento com código entregue.

Fonte: `_reversa_sdd/prd.md#1-visao-geral`, `_reversa_forward/012-atualizacao-epochdb/audit/requirements-audit.md#q-003-q-004-q-007`, `_reversa_forward/012-atualizacao-epochdb/audit/cross-check.md#a001-a004`

---

## 3. Escopo (IN)

| Item | Detalhe | Fonte |
|------|---------|-------|
| Atualização de versão | Pin da biblioteca EpochDB de 1.11.2 para 1.14.2 em todos os locais de declaração de dependência | `_reversa_sdd/prd.md#21-escopo-in` |
| Lockfile | Re-resolução do lockfile para refletir a nova versão e dependências transitórias | `_reversa_sdd/prd.md#21-escopo-in` |
| Arquivos de import direto | Ajuste dos módulos que consomem a API pública do EpochDB para respeitar breaking changes da 1.14.2 | `_reversa_sdd/prd.md#21-escopo-in` |
| Cliente remoto | Novos endpoints e política de retry em 503/429 | `_reversa_sdd/prd.md#21-escopo-in` |
| Fachada vetorial | Novos parâmetros de query e limite `MAX_QUERY_K=50` | `_reversa_sdd/prd.md#21-escopo-in` |
| Recuperador | Cold-tier BM25, `MAX_QUERY_K`, decomposição de query | `_reversa_sdd/prd.md#21-escopo-in` |
| Grafo | `entity_graph` com profundidade 1–10 hops | `_reversa_sdd/prd.md#21-escopo-in` |
| EpochDBMultiTenantServer | Isolamento por tenant, namespaces aninhados, wildcard `*`/`all`, allowlist ORM | `_reversa_sdd/prd.md#21-escopo-in` |
| Adaptador de memória | Mapeamento CoALA → EpochDB com novos métodos e `entity_graph` | `_reversa_sdd/prd.md#21-escopo-in` |
| Testes dependentes | Atualização e adição de regressão em `rag/tests/` e `memoria_agentica/tests/` (~26 arquivos) | `_reversa_sdd/prd.md#21-escopo-in` |
| Configuração | Novas variáveis de ambiente do EpochDB 1.14.2 | `_reversa_sdd/prd.md#21-escopo-in` |
| Docker/Compose | Serviço `epochdb` na mesma imagem, porta 8001, rede `backend` | `_reversa_sdd/prd.md#21-escopo-in` |
| Dockerfile | Verificação de novas dependências transitórias | `_reversa_sdd/prd.md#21-escopo-in` |
| Scripts de release | Validação do EpochDB no smoke de release | `_reversa_sdd/prd.md#21-escopo-in` |
| Testes de rede/ambiente | Validação do serviço `epochdb` | `_reversa_sdd/prd.md#21-escopo-in` |
| Governança/Compliance | Purge best-effort no EpochDB (LGPD) | `_reversa_sdd/prd.md#21-escopo-in` |

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Mudança de banco RAG (ex: voltar para ChromaDB/pgvector/Neo4j) | Já removido na feature 009; seria retrocesso arquitetural |
| Atualização para versão intermediária (ex: 1.12.0) | Adiaria a adoção da versão mais recente e suas correções críticas |
| Suporte a replicas/sharding ativo-ativo | Requer infraestrutura adicional; não é objetivo desta versão |
| Novos modelos de embedding/extração próprios (0.6b, 0.8B) | Opcional; pode ser avaliado em versão futura |
| Interface Studio UI do EpochDB | Não faz parte do Harness Base PME (o EpochDB é usado como biblioteca/serviço interno) |
| Novos endpoints `/adaptive_query`, `/stream` no wrapper Harness | T006 marcado 🔴 não aplicável nesta feature — depende de decisão futura (pode ser avaliado na feature 015). Fora do escopo da 012. |
| Alteração do contrato de persistência RAG (BaseVetorial, RepositorioRagEpochDB) | Mantida a mesma interface externa |

Fonte: `_reversa_sdd/prd.md#22-escopo-out`, `_reversa_forward/012-atualizacao-epochdb/actions.md#observacoes`

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação | Fonte | Confiança |
|----|-----------|----------------------|-------|-----------|
| RF-01 | O projeto deve usar `epochdb==1.14.2` | Declaração de dependência e lockfile refletem a versão 1.14.2 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-02 | O contrato público do EpochDB deve ser respeitado | Teste de contrato upstream passa com a API 1.14.2 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟡 |
| RF-03 | O repositório RAG sobre EpochDB deve funcionar | Teste do backend RAG passa em modo embarcado | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-04 | A fachada vetorial deve indexar e buscar chunks | Teste da fachada vetorial passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-05 | O recuperador deve orquestrar busca vetorial e de grafo | Teste do recuperador passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-06 | O grafo deve consultar via `multi_hop`/KG | Teste do grafo passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-07 | O servidor multi-tenant deve rotear por `X-Tenant` | Teste do servidor multi-tenant passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-08 | O cliente remoto deve fazer retry em 503/429 | Teste do cliente remoto passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-09 | O adaptador de memória deve mapear CoALA → EpochDB | Teste do adaptador de memória passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-10 | O purge LGPD deve funcionar no EpochDB | Teste de governança/retenção passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-11 | O isolamento por tenant/namespace deve ser mantido | Testes de isolamento de tenant e matriz de isolamento passam | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟡 |
| RF-12 | O comando `epochdb_server` deve subir isoladamente | Teste dedicado ao comando `epochdb_server` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-13 | O serviço `epochdb` no compose deve passar no healthcheck | `curl -f http://localhost:8001/health` retorna 200 | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |
| RF-14 | O smoke de release deve validar EpochDB | `scripts/smoke_release.sh` passa | `_reversa_sdd/prd.md#3-requisitos-funcionais` | 🟢 |

---

## 6. Cenários Gherkin — Requisitos Críticos (RF-01 a RF-05, RF-11)

### RF-01: Versão do EpochDB

**Cenário feliz:** Declaração de versão consistente
```
Given que o projeto declara a dependência do EpochDB
Quando o lockfile é resolvido
Então a versão efetiva do EpochDB é 1.14.2
```

**Cenário triste:** Versão divergente entre declaração e lockfile
```
Given que o `pyproject.toml` declara `epochdb==1.14.2`
E o `uv.lock` contém uma versão diferente
Quando `uv lock --check` é executado
Então a execução falha com erro de inconsistência de versão
```

**Edge case:** Versão intermediária não aceita
```
Given que o projeto declara `epochdb==1.13.0`
Quando a suíte de validação é executada
Então a build é rejeitada (apenas 1.14.2 é aceita)
```

### RF-02: Contrato público do EpochDB

**Cenário feliz:** Contrato upstream respeitado
```
Given que a API pública do EpochDB 1.14.2 está instalada
Quando o teste de contrato upstream é executado
Então imports, `remember_batch` e `EpochDBRequestHandler` funcionam conforme a nova API
```

**Cenário triste:** Assinatura de método quebrada
```
Given que um módulo chama um método com assinatura da 1.11.2
Quando o método é invocado contra a API 1.14.2
Então o teste de contrato detecta a incompatibilidade e falha
```

### RF-03: Repositório RAG sobre EpochDB

**Cenário feliz:** Inserção e busca em modo embarcado
```
Given um repositório RAG sobre EpochDB em modo embarcado (`EPOCHDB_URL` vazio, `tmp_path`)
Quando um chunk é inserido e depois buscado por similaridade
Então o chunk é recuperado com o namespace do tenant correto
```

**Cenário triste:** Sem serviço externo disponível
```
Given que não há serviço externo do EpochDB rodando
Quando o teste de backend é executado em modo embarcado
Então o teste passa usando apenas o armazenamento local em `tmp_path`
```

### RF-04: Fachada vetorial

**Cenário feliz:** Indexação e busca de chunks
```
Given a fachada vetorial configurada com `MAX_QUERY_K=50`
Quando chunks são indexados e uma busca vetorial é executada
Então os resultados respeitam o limite de 50 e retornam chunks relevantes
```

**Edge case:** `k` acima do limite
```
Given uma busca com `k > 50`
Quando a fachada vetorial processa a consulta
Então o resultado é limitado a 50 itens (`MAX_QUERY_K`)
```

### RF-05: Recuperador

**Cenário feliz:** Orquestração de busca vetorial e de grafo
```
Given uma consulta de usuário
Quando o recuperador orquestra busca vetorial e busca de grafo
Então o resultado combina ambos os índices dentro do limite total de resultados
```

**Cenário triste:** Consulta vazia
```
Given uma consulta de texto vazio
Quando o recuperador é invocado
Então retorna um resultado vazio sem erro
```

### RF-11: Isolamento por tenant/namespace

**Cenário feliz:** Isolamento rígido entre tenants
```
Given dois tenants diferentes (A e B) com dados próprios
Quando o tenant A consulta seus chunks
Então nenhum dado do tenant B é retornado
```

**Edge case:** Wildcard dentro de um tenant não vaza dados
```
Given um tenant com wildcard `*`/`all` habilitado para agregação interna
Quando o tenant executa uma consulta com wildcard
Então apenas dados do próprio tenant são agregados, sem vazamento cross-tenant
```

---

## 7. Requisitos Não-Funcionais

| ID | Requisito | Detalhe | Fonte | Confiança |
|----|-----------|---------|-------|-----------|
| RNF-01 | Sem regressão de isolamento multi-tenant | Nenhum vazamento de dados entre tenants | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-02 | Modo embarcado deve funcionar em dev/teste | `EPOCHDB_URL` vazio, `tmp_path`, sem serviço externo | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-03 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q`, `makemigrations --check` | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-04 | Sem nova migration gerada | O upgrade do EpochDB não deve criar migrations Django | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-05 | Sem segredos hardcoded | Chaves e tokens continuam no Vault/.env | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |
| RNF-06 | Timeout de fan-out limitado | `COORDINATOR_QUERY_TIMEOUT` / `COORDINATOR_GRAPH_TIMEOUT` default 12s | `_reversa_sdd/prd.md#4-requisitos-nao-funcionais` | 🟢 |

---

## 8. Métricas de Sucesso

- Todos os ~26 arquivos de teste em `rag/tests/` e `memoria_agentica/tests/` passam (100% verde).
- `makemigrations --check` limpo.
- `ruff check .` e `ruff format --check` limpos.
- Serviço `epochdb` no docker-compose sobe e passa no healthcheck.
- Smoke de release (`scripts/smoke_release.sh`) valida build → migrate → health → estáticos → chat autenticado.
- Sem regressão de isolamento por tenant/namespace no RAG e na memória agêntica.

Fonte: `_reversa_sdd/prd.md#5-metricas-de-sucesso`

---

## 9. Não-Objetivos

- Não implementar suporte a replicas/sharding ativo-ativo (pode ser versão futura).
- Não adotar novos modelos de embedding/extração próprios (opcional, versão futura).
- Não criar interface Studio UI do EpochDB.
- Não alterar o contrato de persistência RAG (BaseVetorial, RepositorioRagEpochDB continuam com a mesma interface externa).

Fonte: `_reversa_sdd/prd.md#6-nao-objetivos`

---

## 10. Premissas 🟡 (validar com o usuário)

- O formato de armazenamento em disco do EpochDB 1.14.2 é compatível com o volume `epochdb_data` existente. 🟡
- As dependências transitórias do EpochDB 1.14.2 não entram em conflito com outras dependências do projeto. 🟡
- O `EpochDBMultiTenantServer` (wrapper próprio) continua funcionando com namespaces aninhados e wildcard `*`/`all` sem reescrita completa. 🟡

Fonte: `_reversa_sdd/prd.md#7-premisas`

---

## 11. Componentes Afetados (decomposição por módulo)

| Componente | Spec SDD | Score | Prioridade | Correção de auditoria aplicada |
|------------|----------|-------|------------|--------------------------------|
| Servidor multi-tenant (`EpochDBMultiTenantServer`) | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 1 | Nomenclatura padronizada; wildcard e namespaces aninhados já implementados (T012 reconciliado) |
| Backend EpochDB | `_reversa_sdd/sdd/01-backend_epochdb.md` | 71 | 2 | Sem menção a arquivo específico como solução implícita |
| Cliente remoto | `_reversa_sdd/sdd/02-cliente_epochdb.md` | 65 | 3 | RF-08 mantido com cenário Gherkin de retry |
| Recuperador | `_reversa_sdd/sdd/05-recuperador_epochdb.md` | 63 | 4 | Cenário Gherkin RF-05 adicionado |
| Grafo | `_reversa_sdd/sdd/06-grafo_epochdb.md` | 57 | 5 | RF-06 mantido |
| Fachada vetorial | `_reversa_sdd/sdd/04-fachada_vetorial_epochdb.md` | 56 | 6 | Cenário Gherkin RF-04 adicionado |
| Adaptador de memória | `_reversa_sdd/sdd/07-epoch_adapter.md` | 51 | 7 | RF-09 mantido |
| Contrato de testes | `_reversa_sdd/sdd/08-contrato_testes.md` | 48 | 8 | RF-02 coberto por cenário Gherkin |
| Comando `epochdb_server` | Ação dedicada (nova) | — | — | RF-12 com ação dedicada e teste dedicado |
| Testes de contrato upstream | `_reversa_sdd/sdd/08-contrato_testes.md` | — | — | T006 movido para escopo OUT (não aplicável) |

Fonte: `_reversa_sdd/sdd/`

---

## 12. Personas Impactadas

| Pessoa | Papel | Jornada | Fonte |
|--------|-------|---------|-------|
| Desenvolvedor Backend | Apps `rag/` e `memoria_agentica/` | 7 passos | `_reversa_sdd/personas.md#pessoa-1` |
| DevOps/Infra | Compose, Dockerfile, pyproject, uv.lock, smoke release | 6 passos | `_reversa_sdd/personas.md#pessoa-2` |
| QA | Testes, isolamento multi-tenant, gates de CI, cenários Gherkin | 5 passos | `_reversa_sdd/personas.md#pessoa-3` |

---

## 13. Correções da Auditoria da Feature 012 (pendências resolvidas nesta feature)

| ID da auditoria | Severidade | Eixo | Descrição do finding | Correção aplicada nesta feature |
|-----------------|------------|------|----------------------|---------------------------------|
| Q-003 | Reprovado | Consistência | Termos "servidor multi-tenant" e "EpochDBMultiTenantServer" usados de forma mista | Padronizado para `EpochDBMultiTenantServer` em todo o documento (seções 3, 11, premissa 3) |
| Q-004 | Reprovado | Cobertura de cenários | Não usa Gherkin para casos felizes/tristes/edge cases | Seção 6 adicionada com cenários Gherkin para RF-01 a RF-05 e RF-11 |
| Q-007 | Reprovado | Ausência de solução implícita | Menciona arquivos específicos (pyproject.toml, uv.lock, backend_epochdb.py, servidor_multitenant.py) | Nomes de arquivos removidos das tabelas de escopo; mantida apenas descrição de requisito funcional |
| A001 | HIGH | Cobertura | RF-12 (comando `epochdb_server`) não tem ação dedicada no `actions.md` | RF-12 incluído na tabela de RFs com critério de aceitação e teste dedicado (`test_comando_epochdb_server.py`) |
| A002 | HIGH | Cobertura | T006 marcado [X] mas com nota 🔴 não aplicável; contradiz escopo OUT | T006 movido para escopo OUT (seção 4) com justificativa: endpoints `/adaptive_query`/`/stream` dependem de decisão futura, fora do escopo da 012 |
| A004 | MEDIUM | Coerência com o legado | Código já tem wildcard/namespaces aninhados implementados, mas T012 dizia "não nesta feature" | T012 reconciliado: wildcard e namespaces aninhados são aceitos como entregues; isolamento por tenant mantido |

Fontes: `_reversa_forward/012-atualizacao-epochdb/audit/requirements-audit.md`, `_reversa_forward/012-atualizacao-epochdb/audit/cross-check.md`

---

## 14. Validações de Dúvidas (resolvidas)

| # | Dúvida | Resposta obtida | Ação |
|---|--------|-----------------|------|
| 1 | API pública do EpochDB 1.14.2 tem breaking changes? | **Sim, risco elevado.** Salto de linha 11.x → 1.14.x pode mudar assinaturas de métodos, parâmetros de filtro/escopo e nomes de módulos. | Revisar `CHANGELOG.md`, `docs/api/epochdb.md`, `docs/api/overview.md`, `docs/api/remote-client.md` e `tests/test_api_v1.py` antes de tocar nos módulos de import direto. |
| 2 | Formato de armazenamento em disco mudou? | **Risco de incompatibilidade.** Hot tier e cold tier podem ter estruturas de ficheiros, índices ou metadados não retrocompatíveis. | Fazer snapshot/cópia de segurança do diretório de dados antes do upgrade e testar abertura em ambiente isolado com os mesmos dados. Consultar `docs/guide/tiered-storage.md` e `epochdb/storage/` (`hot_tier.py`, `cold_tier.py`, `skill_index.py`). |
| 3 | `EpochDBMultiTenantServer` com namespaces aninhados/wildcard? | **Ponto crítico de isolamento.** Alterações na interpretação de filtros de privacidade podem abrir ou bloquear acessos indevidamente. | Verificar como `EpochDBMultiTenantServer` (camada sobre `epochdb/api/server.py` e `epochdb/api/db.py`) normaliza e valida namespaces aninhados/wildcards antes de passar consultas ao motor. Comparar com `tests/test_bugfixes_privacy_filters.py`. |

---

## 15. Rodapé

Gerado por `/reversa-requirements` em 2026-12-02  
Feature-base: 012-atualizacao-epochdb  
Status: pronto para `/reversa-plan`

---
