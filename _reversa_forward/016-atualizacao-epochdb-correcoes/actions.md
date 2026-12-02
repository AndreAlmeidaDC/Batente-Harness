# Ações — Feature 016: Correções da Auditoria (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 016-atualizacao-epochdb-correcoes  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/016-atualizacao-epochdb-correcoes/roadmap.md`, `_reversa_forward/016-atualizacao-epochdb-correcoes/investigation.md`

---

## Resumo

- Total de ações: 14
- Total de ações paralelizáveis (`[//]`): 8
- Maior cadeia de dependência: T047 → T048 → T049 → T050 → T051 (5 ações sequenciais)

---

## Fase 1 — Preparação: padronização de nomenclatura e remoção de solução implícita

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T047 | Padronizar nomenclatura: substituir "servidor multi-tenant" por "EpochDBMultiTenantServer" em todo o requirements.md | — | `[//]` | `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | 🟢 | [X] |
| T048 | Remover menção a arquivos específicos (pyproject.toml, uv.lock, backend_epochdb.py, servidor_multitenant.py) das seções de escopo | — | `[//]` | `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | 🟢 | [X] |
| T049 | Adicionar seção 6 com cenários Gherkin para RF-01 a RF-05 e RF-11 | — | `[//]` | `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | 🟢 | [X] |

---

## Fase 2 — Ações dedicadas e ajustes de escopo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T050 | Adicionar ação dedicada para RF-12 (comando `epochdb_server` deve subir) | — | `[//]` | `_reversa_forward/016-atualizacao-epochdb-correcoes/actions.md` | 🟢 | [X] |
| T051 | Mover T006 para escopo OUT com justificativa (endpoints `/adaptive_query`/`/stream` dependem de decisão futura) | T047 | — | `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | 🟢 | [X] |
| T052 | Atualizar T012 para reconciliar: wildcard e namespaces aninhados já implementados no código | T047 | — | `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | 🟢 | [X] |

---

## Fase 3 — Validação e CI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T053 | Validar `makemigrations --check` limpo | T050 | `[//]` | — | 🟢 | [X] |
| T054 | Rodar `ruff check .` e `ruff format --check` limpos | T053 | `[//]` | — | 🟢 | [X] |
| T055 | Rodar suíte de testes do escopo (`pytest -q`) | T048, T049, T050 | — | — | 🟢 | [ ] |
| T056 | Validar `EpochDBMultiTenantServer` com wildcard via smoke release (se Docker disponível) | T049 | `[//]` | — | 🟢 | [ ] |
| T057 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T053 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [X] |

---

## Observações

- T047, T048, T049 são independentes e podem ser executadas em paralelo
- T050 depende apenas de T047 (contexto já conhecido)
- T051 e T052 dependem de T047 (precisam do contexto do requirements atualizado)
- T055 bloqueada se `uv sync` não instalar EpochDB 1.14.2 no venv
- T056 bloqueada se Docker não estiver disponível
- T057 valida que a correção do dashboard não afetou os guardrails da Política de IA

---

Gerado por `/reversa-to-do` em 2026-12-02