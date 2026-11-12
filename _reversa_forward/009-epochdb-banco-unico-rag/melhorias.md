# Melhorias do plano 009 — prioridades de execução

> Feature: `009-epochdb-banco-unico-rag` · Data: `2026-10-03`
> Status: **aprovado** — decisão B2 (embedder proxy) + 9 melhorias
> Nota de vigência (2026-10-07): o mecanismo B2 continua; a escolha genérica local/BYOK descrita abaixo foi superada por modelo local padrão + Gemini somente sob política corporativa explícita. Ver decisões vigentes em `requirements.md` e `plan.md`.
> Objetivo: corrigir erros de documentação/ambiente e encurtar o caminho até o primeiro
> código verde, priorizando o que **reduz atrito** (bloqueio, retrabalho, operação) e
> **melhora usabilidade** (dev, teste, ops, segurança).

## 1. Critérios de priorização

| Prioridade | Significado | Teste de corte |
|------------|-------------|----------------|
| **P0 — Bloqueia** | Sem isso a implementação nem começa ou guia código errado | Falha imediata no gate |
| **P1 — Evita retrabalho** | Decisão estrutural errada = refazer fases inteiras | Custo de mudar depois: alto |
| **P2 — Atrito operacional** | Não quebra nada, mas gera falha silenciosa / restart-loop / dor de dev | Custo de mudar depois: médio |
| **P3 — Validação/polimento** | Confirma que o sistema está como prometido | Existe só para provar |

## 2. Matriz das melhorias

| ID | Melhoria | P | Atrito/usabilidade que resolve | Esforço | Dep. | Verificação (gate) |
|----|----------|---|--------------------------------|---------|------|---------------------|
| M01 | **Spike de instalação**: `uv add epochdb` + wheels em cp314 (hnswlib, pyarrow, z3-solver, rtree) | P0 | Risco silencioso de tudo travar na FASE 0; descoberto tardiamente = dias perdidos | baixo | — | `uv sync` + `python -c "from epochdb.api.db import EpochDB"` |
| M02 | **Reescrever `interfaces/epochdb-http.md`** com rotas reais (`/remember`, `/remember_batch`, `/query`, `/multi_hop`, `/delete`, `/get_timeline`, `/stats` — sem `/forget`, sem `vector`) | P0 | Docs errados guiam implementação errada em T003/T004/T011 | baixo | — | diff de rotas bate com `epochdb/api/server.py` |
| M03 | **Corrigir `test_env_e_rede.py`** (vermelho na suíte) + `EPOCHDB_*` já no `.env.example` | P0 | Suíte nasce vermelha = sinal ruidoso, gates inúteis; dívida 008 | baixo | — | `pytest harness_base_pme/tests/test_env_e_rede.py` verde |
| M04 | **B2 — `RemoteEmbedder` + `POST /internal/embed`**: epochdb embute chamando o app (`rag/embeddings.py` com `tenant=`) | P1 | Chave BYOK sai do vault e egress da rede interna → quebra invariante de segurança + teste de CI; B1 = retrabalho de compose/CI | médio | M01 | teste com falso servidor p/ ambos os lados; invariante de redes intacta |
| M05 | **`auto_extract=False` fixo + triplas vêm do app** (`/remember` com `metadata.triples`) | P1 | Auto-extract puxaria chave LLM nova para o serviço de storage | baixo | M04 | teste: ingestão sem chave LLM no serviço |
| M06 | **Flag transitória `RAG_BACKEND=epochdb\|chroma`** (FASEs 2→5) | P1 | Rollback instantâneo por env em vez de git revert + migrations | baixo | — | teste: flip da env muda backend sem deploy |
| M07 | **Rota `POST /purge_tenant` no wrapper** (para instância → rm dir → dropa registry) | P1 | App mexendo em arquivo de serviço ativo = purga LGPD frágil/race | médio | M02 | teste: purge A não toca B (Gherkin) |
| M08 | **Guarda do modo embarcado p/ Celery worker real** (não só `workers>1` do gunicorn) | P2 | Dois processos escrevendo o mesmo índice em dev = corrupção silenciosa | baixo | — | teste: processo celery recusa modo embarcado |
| M09 | **`healthcheck.start_period: 60s`** no serviço epochdb | P2 | Restart-loop falso por warm-up = ops acha que está quebrado | baixo | — | `docker compose config` + smoke |
| M10 | **Backup quiescido** (`stop epochdb` → tar → start) em `docs/operacao.md` | P2 | Hot-copy de WAL/Parquet em andamento = backup corrompido | baixo | — | procedimento documentado + checklist |
| M11 | **`/remember_batch` na ingestão** | P2 | Ingestão 1-a-1 em doc grande = timeout no Celery = usuário vê erro | baixo | M02 | teste de ingestão multi-chunk |
| M12 | **Corrigir `investigation.md`** (F2 lazy no 1º encode, F3 `/delete`, F10 batch, F11 auto_extract, F12 egress) | P3 | Fonte de verdade da feature mentindo sobre o upstream | baixo | M02 | fatos conferem com o clone `/tmp/epochdb` |
| M13 | **onboarding: teste de egress** (epochdb sem saída; BYOK ainda funciona) + latência do 1º encode | P3 | Prova que segurança e usabilidade entregues são as prometidas | baixo | M04 | passo executável verde |

## 3. Sequência de execução

```
Antes do T001 (FASE 0):
  M01 → M03 → M02          # instala, suíte vermelha, contrato correto

FASE 0 (contrato):
  M04 (RemoteEmbedder) → M05 (triplas)   # T005/T006/T007 novos

FASE 1 (servidor):
  M07 (purge) → M08 (guarda celery) → M09 (start_period)

FASE 2→5 (troca de backend):
  M06 (flag RAG_BACKEND ligada) → swap → M06 desligada na FASE 5
  M11 (batch na indexação)

FASE 6 (produção/docs):
  M10 (backup) → M13 (egress) → M12 (investigation)

Gates finais (T070/T071): inalterados — ruff, ratchet, migrations, suíte, smoke
```

## 4. Definição de pronto por prioridade

- [ ] **P0**: `uv sync` importa epochdb · contrato de rotas = upstream · `test_env_e_rede` verde
- [ ] **P1**: `RemoteEmbedder` com chave no vault apenas · `auto_extract` off testado · flag de rollback com teste · purga em 2 tenants
- [ ] **P2**: dev não corrompe índice com celery · healthcheck sem flake · backup procedimentado · ingestão em batch
- [ ] **P3**: investigation coerente · onboarding egress verde

## 5. Impacto esperado

| Métrica | Antes | Depois |
|---------|-------|--------|
| Risco de retrabalho de fases | alto (docs errados, B1 quebra CI) | baixo (contrato verificado, invariante intacta) |
| Tempo até 1º código verde | incerto (wheels py314) | M01 resolve em <1h |
| Rollback de troca de backend | git revert + migrations | 1 env flip |
| Dor de operação (backup/purga/healthcheck) | 3 armadilhas conhecidas | procedimentos + rotas dedicadas |

## 6. Rastreabilidade

- B2 e as melhorias M01–M13 estão refletidas em: `roadmap.md` (D-02/D-06/D-07/D-08/D-09), `plan.md` (D6), `requirements.md` (RF-02/RF-06/RF-09/RNF), `actions.md` (T000–T007), `data-delta.md`, `investigation.md`, `onboarding.md`, `interfaces/`.
- Decisão registrada no `progress.jsonl` da feature.
