# Requisitos — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_sdd/personas.md`, `_reversa_sdd/sdd/`

**Data:** 2026-12-01
**Feature:** 014-isolamento-departamento-namespaces
**Estágio:** requirements
**Depende de:** Feature 013 (contexto pleno/wildcard)

---

## 1. Contexto

Pequenas empresas brasileiras têm múltiplos departamentos (comercial, financeiro, RH, suporte) que não devem ver os dados uns dos outros, mesmo dentro do mesmo tenant. Hoje, o `EpochDBMultiTenantServer` isola por diretório físico por tenant, mas não oferece isolamento por departamento dentro de um tenant.

O EpochDB 1.14.2 suporta namespaces aninhados arbitrários (`tenant/dealer-group/dealer/store`) com scoped API keys e `HTTP 403` para partições não autorizadas. O wrapper Harness precisa ser estendido para expor esse recurso.

Fonte: `_reversa_forward/012-atualizacao-epochdb/investigation.md#4-novidades-do-epochdb-1-14-2`, `_reversa_forward/013-contexto-pleno-wildcard/investigation.md`

---

## 2. Objetivo

Permitir isolamento RBAC granular dentro de uma mesma PME via namespaces aninhados (`tenant/departamento/setor`), de modo que cada departamento acesse apenas seus próprios dados, com scoped API keys que negam acesso a partições não autorizadas (403).

---

## 3. Escopo (IN)

| Item | Detalhe | Fonte |
|------|---------|-------|
| Suporte a namespaces aninhados no `EpochDBMultiTenantServer` | Permitir caminhos hierárquicos (`tenant/departamento/setor`) | `_reversa_forward/012-atualizacao-epochdb/investigation.md#4-novidades-do-epochdb-1-14-2` |
| Scoped API keys por departamento | Chave de API restrita a folha específica ou sub-árvore | EpochDB 1.14.2 hierarchical scoping |
| HTTP 403 para partições não autorizadas | Tentativa de acessar namespace fora do escopo retorna 403 | Segurança crítica — LGPD |
| Validação de caminho de namespace | Validar que o caminho aninhado pertence ao tenant | Isolamento multi-tenant |
| Testes de isolamento por departamento | Validar que departamento A não vê dados do departamento B | `rag/tests/test_isolamento.py` |
| Documentação no adendo de sync | Registrar o delta na extração | `_reversa_sdd/addenda/` |

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Wildcard `*`/`all` (contexto pleno) | É a feature 013, não esta |
| Adaptive Query (`/adaptive_query`) | É a feature 015, não esta |
| Alteração no modelo `PoliticaIA` | Namespaces aninhados são decisão técnica de memória |
| Replicas/sharding ativo-ativo | Infraestrutura adicional, não objetivo desta versão |
| Interface Studio UI do EpochDB | Não faz parte do Harness Base PME |

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação | Fonte | Confiança |
|----|-----------|----------------------|-------|-----------|
| RF-01 | O `EpochDBMultiTenantServer` deve aceitar namespaces aninhados (`tenant/departamento/setor`) | Consulta com caminho aninhado acessa apenas o sub-namespace | EpochDB 1.14.2 hierarchical scoping | 🟡 |
| RF-02 | Departamentos isolados dentro de um tenant | Departamento A não acessa dados do departamento B | Isolamento multi-tenant / LGPD | 🟢 |
| RF-03 | Scoped API keys negam acesso a partições não autorizadas | Tentativa de acessar namespace fora do escopo retorna 403 | Segurança crítica | 🟢 |
| RF-04 | Caminho de namespace validado contra o tenant | Caminho que não pertence ao tenant é rejeitado | Isolamento multi-tenant | 🟢 |
| RF-05 | Testes de isolamento por departamento | `test_isolamento.py` passa com namespaces aninhados | `rag/tests/test_isolamento.py` | 🟢 |
| RF-06 | Comando `epochdb_server` sobe com namespaces aninhados | `test_comando_epochdb_server.py` passa | `rag/tests/test_comando_epochdb_server.py` | 🟢 |

---

## 6. Requisitos Não-Funcionais

| ID | Requisito | Detalhe | Fonte | Confiança |
|----|-----------|---------|-------|-----------|
| RNF-01 | Sem vazamento de dados entre departamentos via namespaces aninhados | Departamento B não acessa dados do departamento A | LGPD / isolamento | 🟢 |
| RNF-02 | Modo embarcado deve funcionar com namespaces aninhados em dev/teste | `EPOCHDB_URL` vazio, `tmp_path` | `_reversa_forward/012-atualizacao-epochdb/roadmap.md` | 🟢 |
| RNF-03 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q`, `makemigrations --check` | Gates de CI | 🟢 |
| RNF-04 | Sem nova migration gerada | Namespaces aninhados não criam migrations Django | RNF-04 da feature 012 | 🟢 |
| RNF-05 | Sem segredos hardcoded | Chaves e tokens continuam no Vault/.env | RNF-05 da feature 012 | 🟢 |

---

## 7. Métricas de Sucesso

- Consulta com namespace aninhado acessa apenas o sub-namespace correto
- Departamento A não acessa dados do departamento B
- Scoped API keys retornam 403 para partições não autorizadas
- Todos os testes de isolamento passam (100% verde)
- `makemigrations --check` limpo, `ruff` limpo

---

## 8. Não-Objetivos

- Não implementar wildcard `*`/`all` (feature 013)
- Não implementar Adaptive Query (feature 015)
- Não alterar o modelo `PoliticaIA`
- Não implementar replicas/sharding

---

## 9. Premissas 🟡 (validar com o usuário)

- O formato de armazenamento em disco do EpochDB 1.14.2 é compatível com namespaces aninhados (herdado da feature 012) 🟡
- O `EpochDBMultiTenantServer` pode ser estendido para namespaces aninhados sem reescrita completa 🟡
- Departamentos são mapeados para sub-namespaces no EpochDB (mapeamento definido fora do escopo técnico) 🟡

---

## 10. Pontos em Aberto `[DÚVIDA]`

1. [DÚVIDA] Como os departamentos são mapeados para caminhos de namespace aninhado? (ex: `tenant/departamento/comercial` vs `tenant/comercial`) (escopo de negócio)
2. [DÚVIDA] A scoped API key é passada no header `X-Tenant` ou em um novo header? (interface técnica)
3. [DÚVIDA] A validação de caminho de namespace é feita no servidor ou no cliente? (escopo técnico)

---

## 11. Componentes Afetados

| Componente | Arquivo principal | Spec SDD | Score | Prioridade |
|------------|-------------------|----------|-------|------------|
| Servidor multi-tenant (namespaces aninhados) | `rag/services/servidor_multitenant.py` | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 1 |
| Registro de instâncias | `rag/services/servidor_multitenant.py` (`RegistroEpochDB`) | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 2 |
| Cliente remoto | `rag/services/cliente_epochdb.py` | `_reversa_sdd/sdd/02-cliente_epochdb.md` | 65 | 3 |
| Testes de isolamento | `rag/tests/test_isolamento.py` | — | — | 4 |

---

## 12. Personas Impactadas

| Pessoa | Papel | Jornada | Fonte |
|--------|-------|---------|-------|
| Desenvolvedor Backend | Apps `rag/` | Estender `servidor_multitenant.py` e `RegistroEpochDB` para namespaces aninhados | `_reversa_sdd/personas.md#pessoa-1` |
| DevOps/Infra | Compose, smoke release | Validar namespaces aninhados no healthcheck | `_reversa_sdd/personas.md#pessoa-2` |
| QA | Testes de isolamento | Validar que departamentos não vazam dados entre si | `_reversa_sdd/personas.md#pessoa-3` |
| Administrador de Tenant | Configura departamentos e scoped keys | Define quais departamentos acessam quais namespaces | Política de IA seção conformidade |

---

---
Gerado por /reversa-requirements em 2026-12-01