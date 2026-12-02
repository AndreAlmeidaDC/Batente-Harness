# SDD — Rastreamento de RAG Auditable (Justificativa Legal e Chunks Selecionados)

> Identificador: `008-alta-coesao-baixo-acoplamento / RAG-RASTREAMENTO`
> App: `rag` + `observabilidade` + `auditoria`
> Data: 23/11/2026
> Status: Proposta para implementação
> Parte da documentação de RAG: [`docs/rag/README.md`](./README.md)

---

## 1. Contexto e Problema

O motor de RAG híbrido do Harness Base PME (vetor + grafo sobre EpochDB) já recupera
chunks, registra `RagQueryLog` (consulta, modo, contagem, duração) e expõe `fontes`
com preview dos trechos. No entanto, **não há rastreamento persistente e vinculado por
turno de sessão** que responda a três perguntas de auditoria:

1. **Provar que foi feito**: qual sessão/turno disparou a recuperação RAG, com que
   política, modelo, camadas e duração?
2. **Está certo**: quais chunks foram efetivamente selecionados, com que score,
   por que passaram pelo filtro de similaridade e MMR, e entraram no contexto?
3. **Por que esse chunk (justificativa legal)**: qual foi o critério de seleção
   (top-k, threshold, MMR, camada de isolamento), qual a fonte do documento e qual
   a base legal (LGPD Art. 9/11 + PL 2338) que autoriza o uso daquele conteúdo?

Sem esse rastreamento vinculado ao turno da sessão, o time de compliance não consegue
gerar evidência auditável para um processo LGPD ou PL 2338.

---

## 2. Requisitos

### 2.1 Funcionais

| ID | Requisito | Critério de Aceitação |
|----|-----------|----------------------|
| RF-01 | Toda recuperação RAG disparada dentro de um turno de sessão deve gerar uma **trilha de rastreamento** vinculada à `AgentSession` e ao `turno`. | Existe registro em banco por chamada RAG com `session_id`, `turno`, `timestamp`. |
| RF-02 | Cada chunk selecionado deve ser registrado individualmente com ID, score, posição no ranking, fonte (documento/página/seção) e critério de seleção. | Tabela de chunks selecionados com FK para a consulta RAG e para `RagChunk`. |
| RF-03 | A decisão de política (vetor/grafo/hibrido, camadas, threshold, MMR) deve ser gravada. | Campo `decisao_politica` serializado na trilha. |
| RF-04 | A justificativa legal (base legal, fundamento, PII detectada/anonimizada) deve ser preenchível por responsável de compliance. | Campo `justificativa_legal` e `base_legal` editável via dashboard/admin. |
| RF-05 | O dashboard de auditoria deve exibir, por sessão/turno, a sanfona com: consulta (redigida), chunks selecionados, fontes, decisão de política e justificativa legal. | View HTML/JSON consumível pelo frontend existente. |
| RF-06 | A trilha deve respeitar isolamento por tenant (multi-tenant). | Todas as consultas filtradas por `tenant_id`. |
| RF-07 | A retenção da trilha deve seguir a política existente (`limpar_retidos`, 90 dias operacional / 180 dias auditoria). | Novas tabelas incluídas em `_consultas_retencao` de `observabilidade/compliance.py`. |

### 2.2 Não-funcionais

| ID | Requisito | Critério |
|----|-----------|----------|
| RNF-01 | Sem conteúdo sensível (prompt completo, chunks integrais com PII) em claro no banco de auditoria. | Consulta redigida (máx. 120 chars), chunks armazenados apenas por ID + metadata (score, fonte). Texto do chunk só via `RagChunk` (não duplicado). |
| RNF-02 | Falha no rastreamento nunca quebra a recuperação RAG. | Hook de rastreamento com `try/except` e log, igual a `registrar_recuperacao` em `rag/services/auditoria_rag.py`. |
| RNF-03 | Conformidade com traceability matrix (todo `.py` novo mapeado). | `python scripts/validate_traceability.py` passa. |
| RNF-04 | Lint e formatação (`ruff check`, `ruff format --check`). | Sem novos erros de lint. |

---

## 3. Modelo de Dados

### 3.1 Novas tabelas (app `rag`)

#### `RagTrilhaConsulta` (nova)

Uma linha por chamada RAG dentro de um turno de sessão.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | BigAutoField | PK |
| `sessao` | FK → `agente_runtime.AgentSession` | Sessão do agente (turno) |
| `turno` | PositiveIntegerField | Número do turno |
| `tenant_id` | FK → `multi_tenant.Tenant` | Isolamento multi-tenant |
| `department_id` | FK → `multi_tenant.Department` | Departamento |
| `consulta_redigida` | CharField (máx. 200) | Consulta truncada e mascarada (sem PII) |
| `modo` | CharField | `hibrido`, `vetor`, `grafo` |
| `camadas` | JSONField | Camadas consultadas (ex: `["agente", "departamento"]`) |
| `top_k_solicitado` | PositiveIntegerField | Top-k pedido |
| `top_k_retornado` | PositiveIntegerField | Top-k efetivamente retornado |
| `similaridade_minima` | DecimalField | Threshold aplicado |
| `mmr_habilitado` | BooleanField | Se MMR foi aplicado |
| `mmr_lambda` | DecimalField | Lambda do MMR |
| `decisao_politica` | JSONField | Serialização da decisão (provedor, modelo, fingerprint, etc.) |
| `duracao_ms` | PositiveIntegerField | Latência da recuperação |
| `resultados_count` | PositiveIntegerField | Total de resultados (chunks + entidades + relações) |
| `status` | CharField | `ok`, `desligado`, `indisponível`, `erro` |
| `erro` | TextField | Mensagem de erro (se houver) |
| `justificativa_legal` | TextField | Justificativa preenchida pelo compliance (blank default) |
| `base_legal` | CharField | Artigo LGPD / PL 2338 (ex: "LGPD Art. 9º, II") |
| `responsavel_compliance` | FK → `multi_tenant.Employee` (nullable) | Quem preencheu a justificativa |
| `created_at` | DateTimeField | Timestamp |

#### `RagChunkSelecionado` (nova)

Uma linha por chunk selecionado em uma consulta RAG.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | BigAutoField | PK |
| `trilha` | FK → `RagTrilhaConsulta` | Consulta de origem |
| `chunk` | FK → `rag.RagChunk` | Chunk do índice (não duplica texto) |
| `posicao_ranking` | PositiveIntegerField | Posição no resultado (1 = mais relevante) |
| `score_similaridade` | DecimalField | Score de similaridade do chunk |
| `passou_threshold` | BooleanField | Se passou pelo `similaridade_minima` |
| `critério_selecao` | CharField | `top_k`, `mmr`, `grafo`, `hibrido` |
| `usado_no_contexto` | BooleanField | Se o texto do chunk entrou no contexto montado |
| `justificativa_chunk` | TextField | Por que esse chunk específico foi selecionado |
| `created_at` | DateTimeField | Timestamp |

### 3.2 Tabelas já existentes (reutilizadas)

| Tabela | App | Uso no rastreamento |
|--------|-----|---------------------|
| `RagQueryLog` | `rag` / `memoria` | Log operacional existente (mantido para compatibilidade) |
| `RagChunk` | `rag` | Fonte dos chunks selecionados (FK, não duplica conteúdo) |
| `AgentSession` | `agente_runtime` | Sessão vinculada à trilha |
| `AgentTraceEvent` | `agente_runtime` | Eventos de nó/LLM/tool do ciclo ReAct |
| `SessionIO` | `auditoria` | Input/output por turno (já existente) |
| `CustoRecurso` | `agente_runtime` | Custo da chamada RAG (se houver) |

---

## 4. Fluxo de Rastreamento (Integração no Ciclo ReAct)

O ponto de integração é `_recuperar_rag_se_aplicavel()` em
`agente_runtime/grafo/react_loop_helpers.py` (linha 869), que já chama
`recuperar_contexto_agente()` e armazena o `info` no `live_status`.

### 4.1 Fluxo detalhado

```
Turno do usuário (sessão)
        │
        ▼
┌─────────────────────────────────────┐
│ _recuperar_rag_se_aplicavel()       │
│  └─> recuperar_contexto_agente()    │
│         └─> recuperar_chunks_agente()│
│         └─> consultar_entidades()   │
│         └─> consultar_relacoes()    │
│         └─> geracao.montar_contexto()│
│         └─> _registrar_log()        │  (RagQueryLog - já existe)
└─────────────────────────────────────┘
        │
        ▼ (NOVO - RF-01, RF-02, RF-03)
┌─────────────────────────────────────┐
│ registrar_trilha_rag()              │
│  ├─ Cria RagTrilhaConsulta          │  (sessão, turno, modo, camadas, decisão)
│  ├- Para cada chunk:                │
│  │   ├─ Cria RagChunkSelecionado   │  (chunk, score, posição, critério)
│  │   └─ Grava justificativa_chunk  │  (RF-02)
│  └─ Retorna trilha_id               │
└─────────────────────────────────────┘
        │
        ▼ (NOVO - RF-04)
   Dashboard de auditoria edita     │
   justificativa_legal / base_legal │
```

### 4.2 Onde gravar

A função `registrar_trilha_raz` será chamada dentro de `_recuperar_rag_se_aplicavel()`
após obter o `resultado` de `recuperar_contexto_agente()`, com `try/except` para nunca
quebrar o ciclo (RNF-02).

O `live_status` continuará recebendo o `info` existente (estado, duration_ms, chars,
fontes) para exibição no chat, enquanto a trilha persistente fica nas novas tabelas.

---

## 5. Dashboard de Auditoria (Visual)

### 5.1 Views

| View | URL | Descrição |
|------|-----|-----------|
| Lista de trilhas RAG | `/observabilidade/rag/trilhas/` | Tabela por tenant com filtro por sessão, turno, status, período |
| Detalhe da trilha | `/observabilidade/rag/trilhas/<id>/` | Sanfona com consulta redigida, chunks selecionados (score, fonte, critério), decisão de política, justificativa legal |
| Editar justificativa | `/observabilidade/rag/trilhas/<id>/justificativa/` | Formulário para preencher `justificativa_legal` e `base_legal` |
| API JSON | `/observabilidade/api/rag/trilhas/<id>/` | JSON para consumo por frontend externo |

### 5.2 Sanfona de auditoria (por mensagem/turno)

Cada turno com RAG exibe:
- **Consulta** (redigida, máx. 120 chars)
- **Modo** (vetor/grafo/hibrido) e **camadas** (agente/departamento/empresa)
- **Chunks selecionados**: lista com posição, score, documento, página/seção, critério de seleção, "usado no contexto"
- **Decisão de política**: threshold, MMR, top-k, provedor, modelo
- **Justificativa legal**: campo preenchido pelo compliance (ou "Pendente")
- **Status**: ok / desligado / indisponível / erro

### 5.3 Permissões

Reaproveitar `_pode_ver_observabilidade()` de `observabilidade/dashboard.py`:
- Superuser da plataforma
- Admin de departamento/tenant
- Governance com `pode_ver_auditoria`

Escopo por tenant (`_tenant_permitido()`).

---

## 6. Retenção e Compliance (LGPD + PL 2338)

### 6.1 Inclusão em `limpar_retidos()`

As novas tabelas `RagTrilhaConsulta` e `RagChunkSelecionado` devem ser adicionadas
ao `_consultas_retencao()` de `observabilidade/compliance.py`, com:
- Corte operacional: 90 dias (mesmo que `AgentTraceEvent`)
- Corte auditoria: 180 dias (mesmo que `ExecutionAuditRecord` / `ApprovalRecord`)

Isso garante que a trilha de RAG siga a mesma política de retenção das demais tabelas
de auditoria (docs/rag/README.md, seção 9).

### 6.2 Anonimização

A `consulta_redigida` já é truncada (120 chars) e mascarada (chaves de API). Os
chunks são referenciados por ID (não duplicam texto). Não há PII direta nas novas
tabelas além de `responsavel_compliance` (FK para Employee, já existente no sistema).

### 6.3 Base legal sugerida

| Uso | Base legal LGPD | Fundamento PL 2338 |
|-----|----------------|-------------------|
| Recuperação de contexto para resposta de IA | Art. 9º, II (legítimo interesse) | Art. 8º (transparência) |
| Auditoria de decisões de IA | Art. 7º, II (obrigação legal) | Art. 14º (documentação) |

---

## 7. Integração com Observabilidade Existente

| Componente existente | Integração |
|---------------------|------------|
| `AgentTraceEvent` | A `RagTrilhaConsulta` pode ser referenciada via `detalhe` do evento de nó RAG (`tipo="no"`, `no="recuperacao_rag"`). |
| `live_status` | Continua recebendo `info` para exibição no chat (sanfona "Fontes utilizadas"). |
| `observabilidade/dashboard.py` | Reaproveitar `_pode_ver_observabilidade` e `_tenant_permitido`. |
| `observabilidade/compliance.py` | Adicionar novas tabelas a `_consultas_retencao`. |
| `rag/services/auditoria_rag.py` | `registrar_recuperacao` continua como hook leve (log/OTEL); a nova trilha é a camada persistente de auditoria. |

---

## 8. Testes

| Teste | Escopo | Arquivo |
|-------|--------|---------|
| Criação de `RagTrilhaConsulta` + `RagChunkSelecionado` | Modelo | `rag/tests/test_trilha_rag.py` |
| Rastreamento vinculado a sessão/turno | Integração | `rag/tests/test_trilha_rag_integracao.py` |
| Isolamento por tenant | Segurança | `rag/tests/test_trilha_isolamento.py` |
| Retenção (`limpar_retidos` inclui novas tabelas) | Compliance | `observabilidade/tests/test_retencao_trilha_rag.py` |
| Views de dashboard (lista, detalhe, justificativa) | UI | `observabilidade/tests/test_views_rag_trilha.py` |
| Falha no rastreamento não quebra RAG | Resiliência | `agente_runtime/tests/test_trilha_rag_falha_nao_quebra.py` |

Usar fakes próprios (sem `MagicMock` em produção, conforme `docs/standards/python.md`).

---

## 9. Traceability Matrix

Todo arquivo `.py` novo deve ser mapeado em
`_reversa_forward/008-alta-coesao-baixo-acoplamento/traceability_matrix.md`
e ter a linha `# TRACE: 008-alta-coesao-baixo-acoplamento | ... | sha256:...` na primeira linha.

Arquivos previstos:
- `rag/models.py` (alteração - adicionar modelos)
- `rag/services/trilha_rag.py` (novo - serviço de registro)
- `observabilidade/views_rag_trilha.py` (novo - views do dashboard)
- `observabilidade/urls.py` (alteração - adicionar rotas)
- `observabilidade/compliance.py` (alteração - incluir novas tabelas em retenção)
- `agente_runtime/grafo/react_loop_helpers.py` (alteração - chamar registro de trilha)

---

## 10. Critério de Pronto (DoD)

- [ ] `RagTrilhaConsulta` e `RagChunkSelecionado` criados e migrados (`makemigrations --check` limpo)
- [ ] `_recuperar_rag_se_aplicavel` grava trilha sem quebrar o ciclo RAG
- [ ] Views de dashboard (lista, detalhe, justificativa) funcionam e respeitam tenant
- [ ] `limpar_retidos` inclui as novas tabelas
- [ ] `ruff check .` e `ruff format --check` limpos
- [ ] `python scripts/validate_traceability.py` passa (ou `--sync` executado)
- [ ] Testes do escopo verdes (`pytest rag/tests/test_trilha_*.py observabilidade/tests/test_views_rag_trilha.py -q`)
- [ ] SDD revisado e alinhado com implementação

---

## 11. Referências

- [`docs/rag/README.md`](./README.md) — documentação existente de RAG (seção 9: Auditoria e Compliance)
- [`docs/observabilidade.md`](./../observabilidade.md) — arquitetura de observabilidade (4 pilares)
- [`observabilidade/compliance.py`](../observabilidade/compliance.py) — `limpar_retidos`, 7 tabelas
- [`agente_runtime/grafo/react_loop_helpers.py`](../agente_runtime/grafo/react_loop_helpers.py) — `_recuperar_rag_se_aplicavel`, `live_status`
- [`rag/services/auditoria_rag.py`](../rag/services/auditoria_rag.py) — `EventoRecuperacao`, `registrar_recuperacao`
- [`auditoria/models.py`](../auditoria/models.py) — `SessionIO`
- [`_reversa_forward/008-alta-coesao-baixo-acoplamento/traceability_matrix.md`](../../../_reversa_forward/008-alta-coesao-baixo-acoplamento/traceability_matrix.md)
