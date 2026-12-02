# Investigation — Feature 016: Correções da Auditoria (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 016-atualizacao-epochdb-correcoes  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/`

---

## 1. Contexto da investigação

Esta feature investiga e corrige as inconsistências apontadas na auditoria da feature 012 (Atualização do EpochDB 1.11.2 → 1.14.2). A auditoria foi executada com `/reversa-audit` e `/reversa-quality`, gerando os seguintes artefatos:

- `_reversa_forward/012-atualizacao-epochdb/audit/cross-check.md` — 6 findings (A001-A008)
- `_reversa_forward/012-atualizacao-epochdb/audit/requirements-audit.md` — 8 itens de qualidade (Q-001 a Q-008, 3 reprovados)

A feature 016 não altera código de produção além da correção já aplicada (`CustoRecurso` no `views/dashboard.py`). Todas as demais correções são de documentação e planejamento (requirements.md, actions.md, roadmap.md).

---

## 2. Pesquisa de fundo

### 2.1 Nomenclatura inconsistente (Q-003, A003)

O arquivo `requirements.md` da feature 012 usava "servidor multi-tenant" e "EpochDBMultiTenantServer" de forma mista. O código Python usa a classe `EpochDBMultiTenantServer` em `rag/services/servidor_multitenant.py`. A padronização para o nome técnico evita ambiguidade para desenvolvedores que consultam o requirements.

### 2.2 Solução implícita (Q-007)

O requirements mencionava nomes específicos de arquivos (`pyproject.toml`, `uv.lock`, `backend_epochdb.py`, `servidor_multitenant.py`) como se fossem a solução. Um requirements deve descrever o *o quê*, não o *como*. A correção remove esses nomes das tabelas de escopo e mantém apenas a descrição funcional.

### 2.3 Cenários Gherkin ausentes (Q-004)

O requirements não usava Gherkin para descrever cenários de teste. A adição de seção 6 com cenários Given/When/Then para RF-01 a RF-05 e RF-11 melhora a rastreabilidade entre requisitos e testes de aceitação.

### 2.4 Ação dedicada para RF-12 (A001)

RF-12 ("O comando `epochdb_server` deve subir") não tinha ação dedicada no `actions.md`. A correção adiciona o requisito com critério de aceitação e menção ao teste dedicado `test_comando_epochdb_server.py`.

### 2.5 T006 contraditório (A002)

A ação T006 ("Adicionar testes para novos endpoints `/adaptive_query`, `/stream`") estava marcada como [X] mas com nota 🔴 não aplicável. Os endpoints `/adaptive_query` e `/stream` dependem de decisão futura (feature 015) e estão fora do escopo da 012. A correção move T006 para escopo OUT com justificativa.

### 2.6 T012 incoerente (A004)

O código do `servidor_multitenant.py` já implementa suporte a wildcard `*`/`all` e namespaces aninhados, mas o T012 do actions.md dizia "sem wildcard, sem namespaces aninhados nesta feature". A correção reconcilia o planejamento com o código entregue.

---

## 3. Arquivos afetados

| Arquivo | Alteração esperada |
|---------|-------------------|
| `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | Corrigido: nomenclatura padronizada, solução implícita removida, Gherkin adicionado, RF-12 incluído, T006 e T012 ajustados |
| `_reversa_forward/012-atualizacao-epochdb/actions.md` | Pode precisar de atualização para refletir as mudanças no planejamento |
| `_reversa_forward/012-atualizacao-epochdb/roadmap.md` | Pode precisar de atualização para refletir as correções |

---

## 4. Decisões técnicas

| Decisão | Confidência | Justificativa |
|---------|-------------|---------------|
| Padronizar para `EpochDBMultiTenantServer` | 🟢 | Nome técnico da classe Python em `rag/services/servidor_multitenant.py` |
| Remover nomes de arquivos do escopo | 🟢 | Requirements deve descrever o quê, não o como |
| Cenários Gherkin apenas para RF críticos | 🟢 | Limitar a 5 cenários para evitar sobrecarga de documentação |
| T006 movido para escopo OUT | 🟢 | Endpoints `/adaptive_query`/`/stream` dependem de decisão futura (feature 015) |
| T012 reconciliado com código | 🟢 | O código já implementa wildcard e namespaces aninhados; o planejamento deve refletir a realidade |

---

## 5. Padrões aplicáveis

- Nomenclatura: usar nome técnico da classe Python quando se referir a componentes de código
- Requisitos: descrever o quê, não o como (sem nomes de arquivos específicos)
- Cenários de teste: usar Gherkin (Given/When/Then) para requisitos críticos
- Isolamento multi-tenant: manter como princípio inalterável em toda a documentação

---

## 6. Links para fontes externas

- `epochdb/api/server.py` — implementação upstream do servidor HTTP
- `epochdb/api/db.py` — classe EpochDB pública
- `_reversa_sdd/sdd/03-servidor_multitenant.md` — spec SDD do servidor multi-tenant
- `_reversa_sdd/sdd/01-backend_epochdb.md` — spec SDD do backend EpochDB

---

Gerado por `/reversa-plan` em 2026-12-02