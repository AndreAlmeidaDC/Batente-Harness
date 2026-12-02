# Bug — Inconsistências nos requisitos da feature 012 (EpochDB 1.14.2)

**ID canônico:** BUG-20261201-B3C4-inconsistencia-requisitos  
**Display number:** 2  
**Data:** 2026-12-01  
**Status:** open  
**Phase:** triaging  
**Contexto:** atualizacao-epochdb  
**Área:** plataforma  
**Módulo:** rag, interface_no_code  
**Feature:** 012-atualizacao-epochdb  

---

## 1. Descrição

Foram encontradas inconsistências nos artefatos de especificação da feature 012 (Atualização do EpochDB 1.11.2 → 1.14.2) durante a auditoria com `/reversa-audit` e `/reversa-quality`:

### Problema 2.1 — Nomenclatura inconsistente
O arquivo `_reversa_forward/012-atualizacao-epochdb/requirements.md` usa "servidor multi-tenant" e "EpochDBMultiTenantServer" de forma mista, sem padronização. Exemplo: linha 39 menciona "Servidor multi-tenant" e linha 153 menciona "EpochDBMultiTenantServer".

### Problema 2.2 — Dependência incorreta no actions.md
A ação T030 ("Validar que Política de IA continua fail-closed") declara dependência de T025 ("Validar makemigrations --check limpo"), mas não há relação lógica entre validação de migrations Django e validação de guardrails de Política de IA.

### Problema 2.3 — Ação T006 marcada como concluída mas com nota 🔴
A ação T006 ("Adicionar testes para novos endpoints `/adaptive_query`, `/stream`") está marcada como concluída `[X]` no `actions.md`, mas a observação diz que não é aplicável nesta feature e o score é 🔴.

### Problema 2.4 — Código vs planejamento divergente
O código atual do `servidor_multitenant.py` já implementa suporte a wildcard e namespaces aninhados, contradizendo o planejamento da ação T012 que dizia "sem wildcard, sem namespaces aninhados nesta feature".

---

## 2. Traceability (rastreabilidade)

**Specs que definem o comportamento esperado:**
- `_reversa_forward/012-atualizacao-epochdb/requirements.md` — seção 3 (RFs), seção 4 (Escopo OUT)
- `_reversa_forward/012-atualizacao-epochdb/roadmap.md` — seção 2 (Fases), seção 4 (Riscos)
- `_reversa_forward/012-atualizacao-epochdb/actions.md` — T006, T012, T030

**Código afetado:**
- `interface_no_code/views/dashboard.py` — linha 226 (CustoRecurso não importado)
- `rag/services/servidor_multitenant.py` — já tem suporte a wildcard e namespaces aninhados

**Testes existentes relacionados:**
- `rag/tests/test_servidor_multitenant.py` — testes de servidor multi-tenant
- `rag/tests/test_contrato_epochdb_upstream.py` — contrato de teste EpochDB

---

## 3. Causa raiz

Falta de revisão cruzada entre os artefatos de especificação (requirements, roadmap, actions) antes do coding. O código foi implementado em paralelo com o planejamento, gerando divergências.

---

## 4. Correção necessária

1. Padronizar nomenclatura no `requirements.md` (usar "EpochDBMultiTenantServer" consistentemente)
2. Corrigir dependência T030 → T025 no `actions.md` (remover ou ajustar)
3. Ajustar status de T006 no `actions.md` (remover [X] ou atualizar nota)
4. Atualizar `actions.md` T012 para refletir que wildcard e namespaces aninhados já estão implementados no código

---

## 5. Testes de regressão

Não existem testes específicos para consistência de documentação de specs.

---

## 6. Relações

- `related-to`: BUG-20261201-A1B2-custo-recurso-nao-importado (mesmo contexto de atualização EpochDB)

---

**Severidade:** MEDIUM (inconsistências de documentação, não afetam produção diretamente)  
**Prioridade:** P2 (ajuste de documentação)  
**Visibility:** pública  
**Security suspected:** false  
**Spec gap:** false

---