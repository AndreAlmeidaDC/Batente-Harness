# Requisitos — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-requirements`.
> Ancora em: `_reversa_sdd/prd.md`, `_reversa_sdd/ideation.md`, `_reversa_sdd/personas.md`, `_reversa_sdd/sdd/`

**Data:** 2026-12-01
**Feature:** 015-adaptive-query
**Estágio:** requirements
**Depende de:** Feature 013 (contexto pleno/wildcard)

---

## 1. Contexto

O Harness Base PME usa RAG híbrido (vetorial + grafo). Às vezes a busca vetorial não encontra o resultado ideal, às vezes o grafo é melhor, e às vezes a busca por palavra-chave (BM25) é o que falta. O `RecuperadorRagEpochDB` atualmente orquestra essas camadas no Python com lógica hardcoded.

O EpochDB 1.14.2 introduz o `AdaptiveQuery` com `AdaptiveRouter`, que roteia e executa a query de forma inteligente, escolhendo automaticamente a melhor estratégia (vetorial, grafo, BM25, híbrido) com base na consulta.

Fonte: `_reversa_forward/012-atualizacao-epochdb/investigation.md#4-novidades-do-epochdb-1-14-2`

---

## 2. Objetivo

Implementar suporte a `/adaptive_query` no `EpochDBMultiTenantServer`, permitindo que o EpochDB escolha automaticamente a melhor estratégia de recuperação para cada consulta, simplificando o `RecuperadorRagEpochDB` e melhorando a precisão da busca.

---

## 3. Escopo (IN)

| Item | Detalhe | Fonte |
|------|---------|-------|
| Suporte a `/adaptive_query` no `EpochDBMultiTenantServer` | Expor rota HTTP para adaptive query do EpochDB 1.14.2 | `_reversa_forward/012-atualizacao-epochdb/investigation.md` |
| Roteamento inteligente de busca | O EpochDB escolhe vetorial, grafo, BM25 ou híbrido baseado na consulta | EpochDB 1.14.2 AdaptiveRouter |
| Isolamento por tenant no adaptive query | Consulta adaptativa respeita o isolamento por tenant | Isolamento multi-tenant |
| Testes de adaptive query | Validar que o roteamento funciona corretamente | `rag/tests/test_servidor_multitenant.py` |
| Documentação no adendo de sync | Registrar o delta na extração | `_reversa_sdd/addenda/` |

---

## 4. Escopo (OUT)

| Item | Motivo |
|------|--------|
| Wildcard `*`/`all` (contexto pleno) | É a feature 013, não esta |
| Namespaces aninhados (isolamento por depto) | É a feature 014, não esta |
| Alteração no modelo `PoliticaIA` | Adaptive query é decisão técnica de busca |
| Replicas/sharding ativo-ativo | Infraestrutura adicional, não objetivo desta versão |
| Interface Studio UI do EpochDB | Não faz parte do Harness Base PME |

---

## 5. Requisitos Funcionais

| ID | Requisito | Critério de aceitação | Fonte | Confiança |
|----|-----------|----------------------|-------|-----------|
| RF-01 | O `EpochDBMultiTenantServer` deve expor rota `/adaptive_query` | Consulta com `/adaptive_query` retorna resultado roteado pelo AdaptiveRouter | EpochDB 1.14.2 | 🟡 |
| RF-02 | O adaptive query respeita o isolamento por tenant | Consulta de tenant A não retorna dados de tenant B | Isolamento multi-tenant | 🟢 |
| RF-03 | O `RecuperadorRagEpochDB` pode usar adaptive query como estratégia | O recuperador pode delegar a escolha de estratégia para o EpochDB | `rag/services/recuperador_epochdb.py` | 🟡 |
| RF-04 | Testes de adaptive query | `test_servidor_multitenant.py` passa com `/adaptive_query` | `rag/tests/test_servidor_multitenant.py` | 🟢 |

---

## 6. Requisitos Não-Funcionais

| ID | Requisito | Detalhe | Fonte | Confiança |
|----|-----------|---------|-------|-----------|
| RNF-01 | Sem vazamento de dados entre tenants via adaptive query | Nenhum dado de tenant B acessível por tenant A | LGPD / isolamento | 🟢 |
| RNF-02 | Modo embarcado deve funcionar com adaptive query em dev/teste | `EPOCHDB_URL` vazio, `tmp_path` | `_reversa_forward/012-atualizacao-epochdb/roadmap.md` | 🟢 |
| RNF-03 | CI verde | `ruff check .`, `ruff format --check`, `pytest -q`, `makemigrations --check` | Gates de CI | 🟢 |
| RNF-04 | Sem nova migration gerada | Adaptive query não cria migrations Django | RNF-04 da feature 012 | 🟢 |

---

## 7. Métricas de Sucesso

- Rota `/adaptive_query` exposta e funcional
- Isolamento por tenant preservado em consultas adaptativas
- Recuperador pode delegar escolha de estratégia para o EpochDB
- Todos os testes passam (100% verde)
- `makemigrations --check` limpo, `ruff` limpo

---

## 8. Não-Objetivos

- Não implementar wildcard `*`/`all` (feature 013)
- Não implementar namespaces aninhados (feature 014)
- Não alterar o modelo `PoliticaIA`
- Não implementar replicas/sharding

---

## 9. Premissas 🟡 (validar com o usuário)

- O `AdaptiveRouter` do EpochDB 1.14.2 funciona com o embedder remoto B2 do Harness 🟡
- O `EpochDBMultiTenantServer` pode expor `/adaptive_query` sem reescrita completa 🟡
- O `RecuperadorRagEpochDB` pode integrar com o adaptive query sem quebrar o RAG híbrido existente 🟡

---

## 10. Pontos em Aberto `[DÚVIDA]`

1. [DÚVIDA] O `AdaptiveRouter` requer um modelo de extração próprio? Como isso se integra com o embedder remoto B2 do Harness? (escopo técnico)
2. [DÚVIDA] O adaptive query deve substituir completamente o `RecuperadorRagEpochDB` ou ser uma opção adicional? (decisão de arquitetura)
3. [DÚVIDA] O contexto_window do adaptive query é passado pelo cliente ou calculado automaticamente? (interface técnica)

---

## 11. Componentes Afetados

| Componente | Arquivo principal | Spec SDD | Score | Prioridade |
|------------|-------------------|----------|-------|------------|
| Servidor multi-tenant (adaptive query) | `rag/services/servidor_multitenant.py` | `_reversa_sdd/sdd/03-servidor_multitenant.md` | 77 | 1 |
| Recuperador | `rag/services/recuperador_epochdb.py` | `_reversa_sdd/sdd/05-recuperador_epochdb.md` | 63 | 2 |
| Cliente remoto | `rag/services/cliente_epochdb.py` | `_reversa_sdd/sdd/02-cliente_epochdb.md` | 65 | 3 |
| Testes | `rag/tests/test_servidor_multitenant.py` | — | — | 4 |

---

## 12. Personas Impactadas

| Pessoa | Papel | Jornada | Fonte |
|--------|-------|---------|-------|
| Desenvolvedor Backend | Apps `rag/` | Expor `/adaptive_query` no servidor + integrar no recuperador | `_reversa_sdd/personas.md#pessoa-1` |
| DevOps/Infra | Compose, smoke release | Validar adaptive query no healthcheck | `_reversa_sdd/personas.md#pessoa-2` |
| QA | Testes de roteamento | Validar que adaptive query retorna resultado correto | `_reversa_sdd/personas.md#pessoa-3` |

---

---
Gerado por /reversa-requirements em 2026-12-01