# Requisitos — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_sdd/personas.md`, `_reversa_sdd/sdd/`

**Data:** 2026-12-01
**Feature:** 013-contexto-pleno-wildcard
**Estágio:** requirements
**Depende de:** Feature 012 (EpochDB 1.11.2 → 1.14.2)

---

## 1. Contexto

O Harness Base PME atende PMEs brasileiras com governança de IA. Algumas situações exigem que um agente compreenda TODO o contexto de um cliente ou demanda — por exemplo, um agente de suporte nível 2 que precisa acessar o histórico completo de interações de um cliente em vários departamentos.

Hoje, o `EpochDBMultiTenantServer` isola cada tenant em um diretório físico separado (`<storage_dir>/tenants/<tenant_id>/`), sem suporte a wildcard `*`/`all`. Um agente só consegue acessar o namespace da sessão atual, não conseguindo agregar dados de múltiplos departamentos do mesmo tenant.

O EpochDB 1.14.2 (instalado na feature 012) suporta wildcard `*` e `all` para agregação cross-partition dentro de um tenant, preservando o isolamento entre tenants.

Fonte: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_forward/012-atualizacao-epochdb/investigation.md`

---

## 2. Objetivo

Permitir que agentes com permissão de "contexto pleno" acessem, de forma agregada e segura, todos os namespaces de um tenant via wildcard `*`/`all` no EpochDB, sem quebrar o isolamento entre tenants e sem vazar dados sensíveis entre departamentos de uma mesma PME.

---

## 3. Escopo (IN)

| Item | Detalhe | Fonte |
|------|---------|-------|
| Suporte a wildcard `*`/`all` no `EpochDBMultiTenantServer` | Permitir consulta agregada em todos os namespaces de um tenant | `_reversa_forward/012-atualizacao-epochdb/investigation.md#4-novidades-do-epochdb-1-14-2` |
| Validação de isolamento por tenant | Garantir que wildcard `*` nunca cruze a fronteira do tenant (403 se tentar) | Segurança crítica — LGPD |
| Scoped API keys por agente/usuário | Permitir que apenas agentes autorizados (ex: suporte nível 2, supervisores) usem o wildcard | Governança de IA — Política de IA seção LGPD e conformidade |
| Endpoint HTTP para wildcard | Expor rota no `EpochDBMultiTenantServer` que aceite `namespace=*` ou `namespace=all` | `rag/services/servidor_multitenant.py` |
| Testes de isolamento | Validar que wildcard não vaza dados entre tenants | `rag/tests/test_servidor_multitenant.py`, `rag/tests/test_isolamento_tenant.py` |
| Documentação no adendo de sync | Registrar o delta na extração | `_reversa_sdd/addenda/` |

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Namespaces aninhados (`tenant/dealer-group/dealer/store`) | É a feature 014, não esta |
| Adaptive Query (`/adaptive_query`) | É a feature 015, não esta |
| Alteração no modelo `PoliticaIA` | O wildcard é decisão técnica de memória; a Política de IA já tem guardrails LGPD |
| Replicas/sharding ativo-ativo | Infraestrutura adicional, não objetivo desta versão |
| Interface Studio UI do EpochDB | Não faz parte do Harness Base PME |

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação | Fonte | Confiança |
|----|-----------|----------------------|-------|-----------|
| RF-01 | O `EpochDBMultiTenantServer` deve aceitar `namespace=*` ou `namespace=all` para consulta agregada | Consulta com `*` retorna dados de todos os namespaces do tenant | `_reversa_forward/012-atualizacao-epochdb/investigation.md` | 🟡 |
| RF-02 | O wildcard `*` deve respeitar o isolamento por tenant | Consulta com `*` de tenant A não retorna dados de tenant B | LGPD / isolamento multi-tenant | 🟢 |
| RF-03 | Apenas agentes com permissão de contexto pleno podem usar o wildcard | Tentativa de wildcard por agente sem permissão retorna 403 | Governança de IA | 🟡 |
| RF-04 | O `servidor_multitenant.py` deve validar o escopo do tenant antes de passar a consulta ao motor EpochDB | Nenhuma consulta com wildcard escapa da validação de allowlist | Segurança crítica | 🟢 |
| RF-05 | Testes de isolamento devem cobrir wildcard entre tenants | `test_isolamento_tenant.py` passa com wildcard | `rag/tests/test_isolamento_tenant.py` | 🟢 |
| RF-06 | O comando `epochdb_server` deve subir com suporte a wildcard | `test_comando_epochdb_server.py` passa | `rag/tests/test_comando_epochdb_server.py` | 🟢 |

---

## 6. Requisitos Não-Funcionais

| ID | Requisito | Detalhe | Fonte | Confiança |
|----|-----------|---------|-------|-----------|
| RNF-01 | Sem vazamento de dados entre tenants via wildcard | Nenhum dado de tenant B acessível por tenant A via `*` | LGPD / isolamento | 🟢 |
| RNF-02 | Modo embarcado deve funcionar com wildcard em dev/teste | `EPOCHDB_URL` vazio, `tmp_path` | `_reversa_forward/012-atualizacao-epochdb/roadmap.md` | 🟢 |
| RNF-03 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q`, `makemigrations --check` | Gates de CI | 🟢 |
| RNF-04 | Sem nova migration gerada | O wildcard não cria migrations Django | RNF-04 da feature 012 | 🟢 |
| RNF-05 | Sem segredos hardcoded | Chaves e tokens continuam no Vault/.env | RNF-05 da feature 012 | 🟢 |

---

## 7. Métricas de Sucesso

- Consulta com wildcard `*` retorna dados agregados de todos os namespaces do tenant
- Nenhum vazamento de dados entre tenants via wildcard
- Apenas agentes autorizados conseguem usar o wildcard (403 para não autorizados)
- Todos os testes de isolamento passam (100% verde)
- `makemigrations --check` limpo, `ruff` limpo

---

## 8. Não-Objetivos

- Não implementar namespaces aninhados (feature 014)
- Não implementar Adaptive Query (feature 015)
- Não alterar o modelo `PoliticaIA`
- Não implementar replicas/sharding

---

## 9. Premissas 🟡 (validar com o usuário)

- O formato de armazenamento em disco do EpochDB 1.14.2 é compatível com wildcard (herdado da feature 012) 🟡
- O `EpochDBMultiTenantServer` pode ser estendido para wildcard sem reescrita completa 🟡
- Agentes com "contexto pleno" são definidos por regra de negócio fora do escopo técnico (configuração de papel/permissão no tenant) 🟡

---

## 10. Pontos em Aberto `[DÚVIDA]`

1. [DÚVIDA] Qual mecanismo de autorização deve ser usado para definir quais agentes têm "contexto pleno" (wildcard)? (escopo de negócio)
2. [DÚVIDA] O wildcard deve ser um parâmetro na URL (`?namespace=*`) ou no corpo JSON da requisição? (interface técnica)
3. [DÚVIDA] A consulta agregada com wildcard deve respeitar `MAX_QUERY_K=50` por namespace ou no total? (escopo técnico)

---

## 11. Componentes Afetados

| Componente | Arquivo principal | Spec SDD | Score | Prioridade |
|------------|-------------------|----------|-------|------------|
| Servidor multi-tenant (wildcard) | `rag/services/servidor_multitenant.py` | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 1 |
| Cliente remoto | `rag/services/cliente_epochdb.py` | `_reversa_sdd/sdd/02-cliente_epochdb.md` | 65 | 2 |
| Backend EpochDB | `rag/services/backend_epochdb.py` | `_reversa_sdd/sdd/01-backend_epochdb.md` | 71 | 3 |
| Testes de isolamento | `rag/tests/test_isolamento_tenant.py` | — | — | 4 |

---

## 12. Personas Impactadas

| Pessoa | Papel | Jornada | Fonte |
|--------|-------|---------|-------|
| Desenvolvedor Backend | Apps `rag/` | Estender `servidor_multitenant.py` para wildcard | `_reversa_sdd/personas.md#pessoa-1` |
| DevOps/Infra | Compose, smoke release | Validar wildcard no healthcheck | `_reversa_sdd/personas.md#pessoa-2` |
| QA | Testes de isolamento | Validar que wildcard não vaza entre tenants | `_reversa_sdd/personas.md#pessoa-3` |
| Administrador de Tenant | Configura permissões de agente | Define quais agentes têm contexto pleno | Política de IA seção LGPD |

---

---
Gerado por /reversa-requirements em 2026-12-01