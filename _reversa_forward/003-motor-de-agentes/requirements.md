# Requirements: Motor de Agentes — fundação determinística, auditável e observável

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

Reconstruir a fundação de execução de agentes da plataforma sobre **LangGraph profissional**: cada agente criado pelo usuário nasce com o **harness completo** (persona, topologia, ferramentas, gates, verificação, modelo LLM, limites, auditoria e observabilidade), por padrão. Skills passam a ser apenas a **personalidade** ("prompt sugere, código impõe"). A comunicação **externa** entre agentes/sistemas passa a ser **A2A v1.0** (Linux Foundation). O agente **analista de dados** (DuckDB embedded por sandbox) é um agente pronto que dorme até ser **ativado**, no mesmo padrão de cobrança da plataforma: **por agente criado + execução**. Observabilidade **self-hosted** no padrão Red Hat AgentOps (OTel, rastreio replayável, identidade, guardrails, custo por traço, avaliação por juiz). O framework **Reversa não é tocado** (os 69 skills continuam como metodologia).

## 2. Decisões aprovadas (registro da conversa)

| # | Decisão | Descrição | Confidência |
|---|---------|-----------|-------------|
| D-01 | Base única para todo tipo de agente | Mesmo motor (grafo, checkpointer, auditoria, custo, aprovação, verificação) para agentes de texto, visual, spec ou imagem; o que muda é o **kit** (blueprint + tools + modelo + schema + verifiers), escolhido por **intencionalidade humana** no designer | 🟢 |
| D-02 | Ciclo de vida do agente | `RASCUNHO → PRONTO (dorme) → ATIVO (acionado) → PAUSADO → DESATIVADO`; o analista de dados nasce PRONTO e só consome recursos quando ativado | 🟢 |
| D-03 | Cobrança por agente criado + execução | Modelo de faturamento: criação/ativação do agente + execução (LLM, tools, MCP, APIs, DuckDB, sandbox, armazenamento). O analista segue o mesmo padrão | 🟢 |
| D-04 | LLM como serviço por tenant/agente | Cada tenant pode ter vários modelos configurados e cada agente usa um específico; `RoteadorLLM` vira fábrica de chat models LangChain chamada pelos agentes | 🟢 |
| D-05 | DuckDB embedded por sandbox | Analista de dados usa DuckDB dentro da sandbox como **ferramenta**; dados vêm de uploads (CSV/Parquet/Excel) e snapshots read-only do Postgres com **período de sync definido pelo usuário** | 🟢 |
| D-06 | Observabilidade self-hosted padrão Red Hat | OTel + rastreio replayável, identidade por agente, guardrails de entrada/saída, custo dentro do traço, avaliação contínua (LLM-as-Judge), trilha auditável em infraestrutura própria. Sem SaaS externo | 🟢 |
| D-07 | Skills = personalidade + skill-criadora | Skills seguem o padrão da Anthropic (frontmatter YAML, estrutura progressiva, versionamento); skill `criador-de-skills` valida e publica novas personalidades no catálogo | 🟢 |
| D-08 | A2A v1.0 como padrão externo | Comunicação externa via A2A (AgentCard, tasks, artifacts, OAuth2/PKCE, tenant scoping). MCP permanece apenas como **toolbus interno** | 🟢 |
| D-09 | Reversa intocado | O framework Reversa (69 skills) não é convertido nem modificado | 🟢 |

## 3. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `agente_runtime/grafo/loop.py` | Grafo LangGraph linear (perceber→planejar→agir→observar) com estado TypedDict e persistência manual em `state_data` | 🟢 |
| `agente_runtime/grafo/runtime.py` | Aprovação humana via polling de status (`WAITING_FOR_APPROVAL`) e LLM via `httpx` cru | 🟢 |
| `billing_byok/services/roteador.py` | Roteador BYOK/plataforma com `httpx`, único provedor ativo por tenant | 🟢 |
| `ferramentas/registro.py` | Registry próprio de ferramentas com Pydantic (3 tools) | 🟢 |
| `verificacao/verificadores.py` | Registry plugável de verificadores | 🟢 |
| `contexto/pipeline.py` | Pipeline de contexto em 5 camadas por volatilidade | 🟢 |
| `.agents/skills/` + `.claude/skills/` | 69 skills Reversa — personalidade em markdown, sem grafo determinístico | 🟢 |
| `_reversa_sdd/prd.md` | Paradigma "Agente = Modelo + Harness"; "Código impõe, Prompt sugere" | 🟢 |
| `_reversa_sdd/sdd/agent-runtime.md` | Loop Perceber→Planejar→Agir→Observar com LangGraph, Celery, Anti-Runaway, orçamento | 🟢 |

## 4. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| funcionario-subagente | Concluir tarefas com confiança e um clique | Conversa com o agente; aprova/edita/rejeita ações mutáveis; cada passo é rastreável |
| supervisor-multiagente | Coordenar múltiplos agentes sem perder controle | Cria agentes escolhendo kit (blueprint/tools/modelo); ativa o analista de dados; acompanha custo e trilha por agente |
| super-admin | Governar tenant, planos e auditoria | Vê custo de criação e execução por agente; observa painéis de rastreio; define limites de orçamento |
| analista (especialista) | Responder perguntas de negócio sobre dados | Ativado pelo supervisor; consulta DuckDB sobre uploads e snapshots com SQL determinístico e auditado |

## 5. Regras de negócio novas ou alteradas

1. **RN-01:** Todo agente criado herda o harness completo por padrão (grafo, checkpointer, auditoria, custo, gates, verificação, identidade). A configuração mínima obrigatória é a escolha de kit + personalidade. 🟢
2. **RN-02:** Aprovação humana de ações mutáveis é nativa do grafo (interrupt), nunca sugestão de prompt. 🟢
3. **RN-03:** Modelo LLM é resolvido por tenant/agente via serviço de modelos; chave injetada apenas no transporte, nunca exposta. 🟢
4. **RN-04:** Agente dorme em `PRONTO` até ser ativado; ativação registra custo de provisionamento. 🟢
5. **RN-05:** Dados analisados pelo agente analista nunca tocam o Postgres transacional; DuckDB recebe uploads e snapshots read-only com período definido pelo usuário. 🟢
6. **RN-06:** Comunicação externa entre agentes/sistemas é A2A; MCP é toolbus interno. 🟢
7. **RN-07:** Todo evento de execução (nó, LLM, tool, MCP, API, gate, aprovação, verificação) é gravado com custo no event store, base de faturamento e auditoria. 🟢
8. **RN-08:** Observabilidade é self-hosted (OTel); nenhum dado de telemetria sai da infraestrutura controlada pela plataforma. 🟢

## 6. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | `AgentSpec` declarativo (Pydantic): persona, blueprint, tools, gates, verifiers, limites, output_schema, model_config | Must | Spec validável e serializável; blueprint resolvível para grafo compilável | 🟢 |
| RF-02 | Parser de SKILL.md (frontmatter → AgentSpec) no padrão Anthropic | Must | Frontmatter YAML (nome, descrição, tools, gates, verifiers, blueprint, modelo) validado | 🟢 |
| RF-03 | Checkpointer Postgres do LangGraph como estado durável | Must | Replay, retomada pós-crash e time-travel por thread_id | 🟢 |
| RF-04 | `ServicoDeModelos` (fábrica de chat models LangChain por tenant/agente, BYOK + plataforma, Vault) | Must | Cada agente usa o modelo configurado; chave nunca exposta | 🟢 |
| RF-05 | Modelo de dados `TenantModelConfig` (tenant, provedor, modelo, vault_ref) + FK em `AgentTemplate` | Must | Migração aplicada; admin registra configurações | 🟢 |
| RF-06 | Aprovação humana nativa via `interrupt()` do LangGraph | Must | Sessão congela com status WAITING_FOR_APPROVAL; retoma por thread sem polling | 🟢 |
| RF-07 | Event store `AgentTraceEvent` por nó/turno (LLM, tool, gate, aprovação, verificação, custo) | Must | Toda execução gera eventos consultáveis por sessão/agente/tenant | 🟢 |
| RF-08 | Medição de custo `CustoRecurso` para criação, ativação e execução (LLM, tools, MCP, APIs, DuckDB, sandbox, storage) | Must | Custo por recurso agregável; base das faturas e dos limites de orçamento | 🟢 |
| RF-09 | Blueprint `react_loop` (default) com saída estruturada (Pydantic) | Must | Grafo determinístico; mesmo input → mesma transição de estado | 🟢 |
| RF-10 | Blueprints `vision_loop`, `spec_loop`, `geracao_loop` (mesma base, kits distintos) | Must | Kits registrados e selecionáveis no designer | 🟡 |
| RF-11 | ToolBus LangChain (`@tool`), bridge MCP (langchain-mcp-adapters) e allowlist por agente | Must | Tools validadas com schema; allowlist imposta em código | 🟢 |
| RF-12 | Nós determinísticos de gate de aprovação e verificação (feedback com limite de correções) | Must | Verificador falho injeta feedback; limite de correções respeitado | 🟢 |
| RF-13 | Agente analista de dados (skill `analista-dados`, blueprint `analista_dados`, tool `analise_sql` DuckDB) | Must | Pronto por padrão, dorme até ativação; sync com período do usuário | 🟢 |
| RF-14 | DuckDB embedded por sandbox com ingestão de uploads e snapshots read-only do Postgres | Must | Uploads e snapshot ingeridos; SQL read-only; isolamento por tenant | 🟢 |
| RF-15 | Observabilidade self-hosted (OTel + event store): rastreio replayável, identidade, guardrails, custo por traço, avaliação por juiz | Must | Traço por sessão com custo; guardrails de entrada/saída; painéis | 🟢 |
| RF-16 | Servidor/cliente A2A (a2a-sdk): AgentCard por agente, tasks, artifacts, OAuth2/PKCE, tenant scoping | Must | Agentes descobertos por AgentCard; tarefas A2A executam sessões | 🟢 |
| RF-17 | Skill `criador-de-skills` (padrão Anthropic) integrada ao designer no-code | Must | Nova skill validada e publicada no catálogo | 🟡 |
| RF-18 | Designer no-code expõe kit, tools, gates, output schema e modelo por agente; compila AgentSpec + SKILL.md | Must | Criação de agente gera AgentSpec válido + SKILL.md | 🟡 |

## 7. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Turno médio < 30s (dominado pelo LLM); execução assíncrona via Celery | `agent-runtime.md#RNF-01` | 🟢 |
| Durabilidade | Estado persistido no checkpointer Postgres; recuperável pós-crash | `agent-runtime.md#RNF-02` | 🟢 |
| Segurança | Gatekeeper de tenant antes de toda execução; isolamento multi-tenant em todos os recursos (inclui DuckDB) | `agent-runtime.md#RNF-03` | 🟢 |
| Rastreabilidade | Cada nó, LLM, tool, gate e aprovação registrado com custo | `agent-runtime.md#RNF-04`; Decisão D-07 | 🟢 |
| Escalabilidade | Múltiplas sessões concorrentes por tenant | `agent-runtime.md#RNF-05` | 🟢 |
| Observabilidade | Padrão Red Hat AgentOps: rastreio replayável OTel, identidade, guardrails, custo por traço, avaliação por juiz | Decisão D-06 | 🟢 |
| Compliance | LGPD: dados pessoais com consentimento, minimização, auditoria de acesso | `prd.md#6` | 🟢 |
| Licenciamento | Dependências open-source com uso comercial livre (Apache-2.0/MIT) | Decisão D-06/D-08 | 🟢 |

## 8. Critérios de Aceitação

```gherkin
Funcionalidade: Agente criado com harness completo
  Cenário: supervisor cria agente no designer
    Dado um template com kit, personalidade e modelo configurados
    Quando o agente é ativado
    Então o AgentSpec é válido e o grafo compila
    E o checkpointer Postgres está ativo
    E o event store registra a criação com custo

Funcionalidade: Aprovação humana nativa
  Cenário: agente solicita ação mutável
    Dado um turno cuja ferramenta requer aprovação
    Quando o grafo executa
    Então a sessão congela via interrupt (WAITING_FOR_APPROVAL)
    E retoma por thread_id após decisão humana

Funcionalidade: Analista de dados ativável
  Cenário: supervisor ativa a skill analista de dados
    Dado o agente analista em PRONTO
    Quando o supervisor ativa
    Então o provisionamento registra custo
    E o agente consulta DuckDB sobre uploads/snapshots com período configurado
    E nenhuma consulta toca o Postgres transacional

Funcionalidade: Comunicação externa A2A
  Cenário: sistema externo chama um agente
    Dado um AgentCard publicado para o agente
    Quando o sistema externo envia uma tarefa A2A
    Então a sessão executa e o resultado volta como artefato A2A
    E a ação é auditada e custeada

Funcionalidade: Rastreio replayável
  Cenário: auditor consulta uma execução passada
    Dado um traço com prompt, raciocínio, tools e custo
    Quando o auditor abre a sessão
    Então o traço é replayável e o custo por recurso é visível
```

## 9. Fora de escopo

- Migração/conversão dos 69 skills Reversa em grafos (framework Reversa intocado).
- Treinamento/fine-tuning de modelos.
- Marketplace público de agentes.
- Interface desktop/mobile nativa.
- Integração com LangSmith ou qualquer SaaS de observabilidade.

## 10. Open Questions

| # | Pergunta | Impacto | Prazo |
|---|---------|---------|-------|
| OQ-01 | Período de sync padrão do analista (sob demanda + diário vs outro) | Médio | Fase 2 |
| OQ-02 | Backend de painéis OTel self-hosted (Tempo+Grafana vs SigNoz) | Baixo | Fase 3 |
| OQ-03 | Retomada automática pós-crash vs sempre FAILED | Médio | Fase 0 |