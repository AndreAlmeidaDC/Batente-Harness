# Requisitos — Correção de incompatibilidade do cliente remoto EpochDB 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/architecture.md`, `_reversa_sdd/domain.md`, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/02-cliente_epochdb.md`, `_reversa_sdd/sdd/07-epoch_adapter.md`, `_reversa_forward/012-atualizacao-epochdb/`

**Data:** 2026-12-02
**Feature:** 017-correcao-cliente-remote-epochdb
**Estágio:** requirements

---

## 1. Contexto

O Harness Base PME utiliza o EpochDB como banco único do RAG (feature 009 concluída) e como backend da memória agêntica CoALA (feature 011). A versão atual instalada é `epochdb==1.14.2` (feature 012 já atualizou o pin da dependência).

A versão 1.14.2 do EpochDB mudou a API pública do cliente remoto:

- `RemoteEpochDB.__init__()` agora aceita apenas `(host, port)` em vez de `(url, tenant_id, namespace, timeout, token, cliente, tentativas, espera)`.
- Os métodos mudaram de nome: `guardar` → `remember`, `guardar_lote` → `remember_batch`, `buscar` → `query`, `buscar_grafo` → `multi_hop`, `apagar` → `delete`.
- O parâmetro `namespace` não existe mais na chamada remota.

Dois módulos do Harness consomem essa API antiga e quebram com `TypeError: RemoteEpochDB.__init__() got an unexpected keyword argument 'storage_dir'`:

- `rag/services/cliente_epochdb.py` — `RemoteEpochDB` precisa ser reescrito para a nova API.
- `memoria_agentica/services/epoch_adapter.py` — `EpochAdapter` usa `RemoteEpochDB` com parâmetros antigos.

Testes de backend falham porque não conseguem instanciar o cliente remoto.

---

## 2. Objetivo

Tornar o cliente remoto `RemoteEpochDB` e o adaptador `EpochAdapter` compatíveis com a nova API pública do EpochDB 1.14.2, restaurando a instânciação e as operações de ingestão, busca, grafo e remoção sem regressão de isolamento multi-tenant nem de memória agêntica CoALA.

---

## 3. Escopo (IN)

| Item | Detalhe |
|------|---------|
| Reescrita do `RemoteEpochDB` | Ajustar construtor para `(host, port)` e renomear métodos para `remember`, `remember_batch`, `query`, `multi_hop`, `delete` |
| Atualização do `EpochAdapter` | Ajustar instânciação do `RemoteEpochDB` (remoto) e `EpochDB` (embarcado) para as novas assinaturas |
| Atualização de testes | Atualizar `test_cliente_epochdb.py` e `test_epoch_adapter.py` para a nova API |
| Manutenção de contratos | Preservar os contratos de `rag.contracts` e da memória agêntica (assinaturas externas não mudam) |
| Isolamento multi-tenant | Manter header `X-Tenant` e escopo por tenant/namespace nas chamadas remotas |
| Retry em 503/429/timeout | Manter política de retry existente no cliente remoto |

Fonte: argumento livre do usuário, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/02-cliente_epochdb.md`, `_reversa_sdd/sdd/07-epoch_adapter.md`

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Mudança do servidor EpochDB | O servidor upstream já opera na 1.14.2; não é alvo desta correção |
| Mudança de `backend_epochdb.py` | Já funciona com a API 1.14.2 (modo embarcado); fora do escopo desta correção |
| Atualização do pin `epochdb==1.14.2` | Já feita na feature 012; esta feature corrige o consumo da API, não a versão |
| Novos endpoints `/adaptive_query`, `/stream` | Dependem de decisão futura (feature 015); fora do escopo |
| Namespaces aninhados / wildcard `*` | Matéria da feature 013/014; esta correção mantém o escopo de tenant/namespace atual |
| Mudança de contrato de persistência RAG | `BackendRAG`, `BaseVetorial`, `RepositorioRagEpochDB` continuam com a mesma interface externa |

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação |
|----|-----------|----------------------|
| RF-01 | `RemoteEpochDB.__init__` aceita apenas `(host, port)` | Instânciação sem `TypeError`; parâmetros antigos (`url`, `tenant_id`, `namespace`, `timeout`, `token`, `cliente`, `tentativas`, `espera`) não são mais aceitos |
| RF-02 | Métodos renomeados conforme a API 1.14.2 | `guardar` → `remember`, `guardar_lote` → `remember_batch`, `buscar` → `query`, `buscar_grafo` → `multi_hop`, `apagar` → `delete` |
| RF-03 | Parâmetro `namespace` removido da chamada remota | Nenhuma chamada a `RemoteEpochDB` passa `namespace`; o isolamento segue via header `X-Tenant` |
| RF-04 | `EpochAdapter` instancia `RemoteEpochDB` corretamente no modo remoto | `storage_dir`, `tenant`, `namespace`, `embedding_model`, `dim`, `url`, `token` não são passados ao construtor remoto; apenas `(host, port)` |
| RF-05 | `EpochAdapter` instancia `EpochDB` corretamente no modo embarcado | `EpochDB` (embarcado) mantém seus parâmetros atuais; não é afetado pela mudança do cliente remoto |
| RF-06 | Operações de ingestão funcionam via `RemoteEpochDB` | `remember` e `remember_batch` enviam para `/remember` e `/remember_batch` com header `X-Tenant` |
| RF-07 | Operações de busca funcionam via `RemoteEpochDB` | `query` envia para `/query`; `multi_hop` envia para `/multi_hop` |
| RF-08 | Operação de remoção funciona via `RemoteEpochDB` | `delete` envia para `/delete` |
| RF-09 | Testes do cliente remoto passam | `test_cliente_epochdb.py` passa com a nova API |
| RF-10 | Testes do adaptador de memória passam | `test_epoch_adapter.py` passa com a nova API |

---

## 6. Requisitos Não-Funcionais

| ID | Requisito | Detalhe |
|----|-----------|---------|
| RNF-01 | Sem regressão de isolamento multi-tenant | Nenhum vazamento de dados entre tenants nas chamadas remotas |
| RNF-02 | Contratos externos preservados | `BackendRAG` e a interface da memória agêntica mantêm as mesmas assinaturas |
| RNF-03 | Sem segredos hardcoded | Token e credenciais continuam lidos do settings/vault, não do construtor do cliente |
| RNF-04 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q` (escopo dos testes afetados) |
| RNF-05 | Sem nova migration gerada | A correção não cria migrations Django |

---

## 7. Métricas de Sucesso

- `RemoteEpochDB` instancia com `(host, port)` sem `TypeError`.
- `EpochAdapter` instancia `RemoteEpochDB` no modo remoto sem `TypeError`.
- Testes `test_cliente_epochdb.py` e `test_epoch_adapter.py` passam (100% verde).
- `ruff check .` e `ruff format --check` limpos nos arquivos alterados.
- Sem regressão de isolamento por tenant/namespace no RAG e na memória agêntica.
- `makemigrations --check` limpo.

---

## 8. Não-Objetivos

- Não mudar o servidor EpochDB upstream.
- Não mudar `backend_epochdb.py` (já funciona com a 1.14.2).
- Não adicionar novos endpoints (`/adaptive_query`, `/stream`).
- Não implementar namespaces aninhados nem wildcard `*`/`all`.
- Não alterar o contrato externo de persistência RAG nem da memória agêntica.

---

## 9. Premissas

- O servidor EpochDB 1.14.2 expõe os endpoints `/remember`, `/remember_batch`, `/query`, `/multi_hop`, `/delete` com contrato HTTP compatível com o atualmente consumido pelo Harness.
- O isolamento por tenant no modo remoto continua sendo feito pelo header `X-Tenant` (não por parâmetro `namespace`).
- O `EpochDB` (modo embarcado) mantém sua API atual e não é afetado pela mudança do `RemoteEpochDB`.

---

## 10. Componentes Afetados

| Componente | Arquivo | Natureza da alteração | Prioridade |
|------------|---------|----------------------|------------|
| Cliente remoto | `rag/services/cliente_epochdb.py` | Reescrever construtor e renomear métodos | 1 |
| Adaptador de memória | `memoria_agentica/services/epoch_adapter.py` | Ajustar instânciação do `RemoteEpochDB` (remoto) | 2 |
| Testes do cliente remoto | `rag/tests/test_cliente_epochdb.py` | Atualizar para a nova API | 3 |
| Testes do adaptador | `memoria_agentica/tests/test_epoch_adapter.py` | Atualizar para a nova API | 3 |

---

Gerado por `/reversa-requirements` em 2026-12-02  
Status: pronto para `/reversa-plan`

[DÚVIDA]: 0
