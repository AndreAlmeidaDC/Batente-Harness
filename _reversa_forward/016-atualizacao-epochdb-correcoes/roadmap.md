# Roadmap — Feature 016: Correções da Auditoria (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 016-atualizacao-epochdb-correcoes  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/prd.md`, `_reversa_sdd/`

---

## 1. Visão geral

Aplicar as correções da auditoria de qualidade textual e da cross-check da feature 012 (Atualização do EpochDB 1.11.2 → 1.14.2). Esta feature não altera o escopo funcional da atualização do EpochDB; apenas consolida os requisitos, padroniza a nomenclatura, adiciona cenários Gherkin, inclui a ação dedicada para o comando `epochdb_server`, reconcilia o planejamento com o código entregue e move T006 para escopo fora (out).

A feature depende da feature 012 já concluída (EpochDB 1.14.2 instalada, código aplicado). Apenas ajustes de documentação e planejamento são necessários; nenhuma alteração adicional de código de produção é requerida, exceto a correção do `CustoRecurso` já aplicada no `views/dashboard.py`.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Padronizar nomenclatura no requirements.md | `requirements.md` | Todas as menções usam `EpochDBMultiTenantServer` consistentemente |
| **F2** | Remover solução implícita (nomes de arquivos específicos) | `requirements.md` | Nenhum nome de arquivo específico (pyproject.toml, uv.lock, backend_epochdb.py, etc.) nas seções de escopo |
| **F3** | Adicionar cenários Gherkin para requisitos críticos | `requirements.md` | Cenários Given/When/Then para RF-01 a RF-05 e RF-11 |
| **F4** | Adicionar ação dedicada para RF-12 (comando epochdb_server) | `actions.md` | Nova ação T-XX para validar o comando `epochdb_server` isoladamente |
| **F5** | Ajustar T006 (marcado 🔴 não aplicável) | `actions.md`, `requirements.md` | T006 movido para escopo OUT com justificativa |
| **F6** | Atualizar T012 (código já tem wildcard/namespaces aninhados) | `actions.md`, `requirements.md` | T012 reconciliado: wildcard e namespaces aninhados aceitos como entregues |
| **F7** | Validar CI e consistência | `ruff check`, `ruff format`, `makemigrations --check` | CI verde, sem inconsistências |

---

## 3. Impacto na Política de IA

Esta feature **não altera o modelo `PoliticaIA` nem os guardrails** em `agente_runtime/grafo/politica_guardrails.py`. O EpochDB é infraestrutura de memória, não provedor LLM/tool/MCP/A2A. A Política de IA do tenant continua com fail-closed: sem política ativa, nada externo é liberado.

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Inconsistência residual entre planejamento e código | Baixa | Médio | Revisar cada ação do `actions.md` contra o código entregue |
| Esquecimento de algum requisito funcional | Baixa | Médio | Verificar que todos os 14 RFs têm ação ou cenário correspondente |
| Conflito de dependências entre ações | Baixa | Baixo | Verificar cadeia de dependências no `actions.md` |

---

## 5. Critérios de aceitação (DoD)

- [ ] `requirements.md` usa `EpochDBMultiTenantServer` consistentemente em todas as seções
- [ ] Nenhum nome de arquivo específico (pyproject.toml, uv.lock, backend_epochdb.py, servidor_multitenant.py) aparece como solução implícita nas seções de escopo
- [ ] Seção 6 com cenários Gherkin para RF-01 a RF-05 e RF-11
- [ ] Ação dedicada para RF-12 (comando `epochdb_server`) no `actions.md`
- [ ] T006 movido para escopo OUT com justificativa
- [ ] T012 reconciliado: wildcard/namespaces aninhados aceitos como entregues
- [ ] `ruff check .` e `ruff format --check` limpos
- [ ] `makemigrations --check` limpo

---

## 6. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F4: padronizar nomenclatura, remover solução implícita, adicionar Gherkin, adicionar ação RF-12 |
| 2 | F5-F6: ajustar T006 e T012, reconciliar planejamento com código |
| 3 | F7: validar CI, consistência, e integrar com as features 013-015 |

---

Gerado por `/reversa-plan` em 2026-12-02