# App `memoria_agentica` — Memória Agêntica de Longo Prazo

## Visão Geral

O `memoria_agentica` é o app de memória de longo prazo do Batente. Diferente do app `memoria` (memória de sessão/turno), este app implementa uma arquitetura de **memória agêntica** baseada em 4 camadas (framework CoALA), persistida em EpochDB (banco único do RAG, feature 009), com aprendizado via dreaming (processo offline de consolidação).

O `memoria_agentica` permite que agentes multi-sessão retenham conhecimento entre sessões — evitando que repitam erros, esqueçam preferências ou não acumulem procedimentos. O agente lembra do que aprendeu e injeta esse conhecimento no system prompt de sessões futuras.

## Arquitetura — 4 Camadas CoALA

| Camada | Nome | Descrição | Persistência |
|--------|------|-----------|--------------|
| Camada 1 | **Working Memory** | Memória volátil de turno atual. Conteúdo vivo fica no `state_data` da `AgentSession` + espelho no cache Django (`memoria_working:{sessao_id}`, TTL 24h). | `state_data` + cache Django |
| Camada 2 | **Episodic Memory** | Episódios de sessão (o que aconteceu, quando, com quem). Armazenada no cold tier do EpochDB. | EpochDB |
| Camada 3 | **Semantic Memory** | Notas, fatos, preferências, regras e correções com confiança (0.0-1.0) e proveniência. | EpochDB + espelho Django (`MemoriaNota`) |
| Camada 4 | **Procedural Memory** | Procedimentos/SKILL atoms extraídos de trajetórias bem-sucedidas (AWM pattern). | EpochDB (SKILL atoms) |

## Modelos de Dados

| Modelo | Descrição |
|--------|-----------|
| `ConfiguracaoMemoria` | Configuração de memória por escopo (exatamente um preenchido: tenant, department, agente ou usuario). Controla camadas habilitadas, dreaming, retenção e orçamento de tokens. |
| `MemoriaNota` | Espelho Django de notas semânticas (Camada 3). Contém tipo, conteúdo, confiança, verificação, tags, entidades, fonte e proveniência. `epochdb_id` é a chave de correlação com o EpochDB. |
| `DreamingJob` | Registro de execução do dreaming offline. Registra sessões analisadas, notas criadas/corrigidas/consolidadas/promovidas/expiradas, procedimentos extraídos e tokens consumidos. |
| `SessaoMemoria` | Vínculo entre sessão e memórias usadas/criadas (ação: lida, criada, corrigida, verificada, rejeitada, promovida, expirada). |

## Serviços

| Serviço | Responsabilidade |
|---------|----------------|
| `EpochAdapter` | Adaptador EpochDB 1.14.2. Mapeia `remember`, `search`, `propose` (two-phase commit com `SymbolicValidator` opt-in), `supersede` (por aplicação), `timeline`, `entity_graph`, `get_entity` (com fallback para `query`+`multi_hop` no remoto síncrono), `get_hot_summary_snapshot`, `remember_skill`, `get_skill`, `list_skills`. Suporta novos parâmetros do EpochDB 1.14.x: `expand_hops`, `cold_search_mode`, `context_window`, `MAX_QUERY_K=50`. |
| `WorkingMemory` | Memória volátil de turno. Reside no `state_data` da `AgentSession` + espelho no cache Django (`memoria_working:{sessao_id}`, TTL 24h). |
| `MemoriaService` | Fachada principal. `resolver_escopo()`, `injetar_contexto()` (gate fail-closed de política de IA), `armazenar_episodio()`, `armazenar_nota()`, `armazenar_procedimento()`, `recuperar_memorias()`, `compactar_working()`, `dreaming_run()`. |
| `EscopoService` | Resolve escopo de leitura/escrita por tenant/dept/agente/usuario (exatamente um escopo). |

## Fluxos Principais

### Fluxo 1: Injeção de memória no system prompt

1. **Gate fail-closed (passo 0):** `MemoriaService` verifica se o tenant possui política de IA ativa (`politica_ia.ativo == True`). Sem política ativa, toda operação é bloqueada (fail-closed) e `injetar_contexto` retorna string vazia.
2. `react_loop` inicia turno.
3. `MemoriaService.injetar_contexto(contexto)` é chamado.
4. `resolver_escopo(contexto)` resolve escopos de leitura.
5. Para cada escopo (paralelo): Episodic, Semantic e Procedural são recuperados via EpochDB.
6. Resultados são fundidos, deduplicados, ordenados por relevância e filtrados por confiança ≥ 0.3 e não expirados.
7. String de memória é montada e injetada no system prompt via `WorkingMemory.montar_prompt()`.

### Fluxo 2: Captura de correção (in-session)

1. Usuário envia correção no chat (ex: "O relatório deve ter coluna de desconto").
2. Chat view detecta correção e chama `SemanticMemory.armazenar_nota()` com tipo `correcao` e confiança 0.7.
3. Nota é armazenada na Camada 3 (Semantic).
4. Na próxima sessão, a nota aparece no system prompt (se confiança ≥ 0.3).

### Fluxo 3: Dreaming (offline)

1. Celery beat dispara `dreaming_run` diariamente às 3h.
2. `DreamingJob` é criado (status `rodando`).
3. Transcripts recentes (últimos 7 dias) são buscados no cold tier do EpochDB.
4. Notas existentes são buscadas no hot tier.
5. LLM é chamado com prompt de dreaming para gerar correções, novas notas, consolidações, promoções e expirações.
6. Mudanças são aplicadas via `EpochDB.propose()` (two-phase commit) e `EpochAdapter`.
7. Se `dreaming_revisao_humana=True`, mudanças vão para revisão humana (`aguardando_aprovacao`).
8. `DreamingJob` é atualizado com métricas e status `concluido`.

## Modelos de Dados em Detalhe

### ConfiguracaoMemoria

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `tenant` | FK Tenant | Escopo: tenant |
| `department` | FK Department | Escopo: departamento (opcional) |
| `agente` | FK AgentTemplate | Escopo: agente (opcional) |
| `usuario` | FK User | Escopo: usuário (opcional) |
| `working_habilitado` | Boolean | Camada Working habilitada |
| `episodic_habilitado` | Boolean | Camada Episodic habilitada |
| `semantic_habilitado` | Boolean | Camada Semantic habilitada |
| `procedural_habilitado` | Boolean | Camada Procedural habilitada |
| `dreaming_habilitado` | Boolean | Dreaming habilitado |
| `dreaming_frequencia` | CharField | `diario`, `semanal` ou `manual` |
| `dreaming_revisao_humana` | Boolean | Revisão humana de mudanças do dreaming |
| `dreaming_budget_tokens` | Integer | Orçamento de tokens por job de dreaming |
| `retencao_episodios_dias` | Integer | Retenção de episódios (dias) |
| `retencao_notas_dias` | Integer | Retenção de notas (dias) |
| `anonimizar_dados_sensiveis` | Boolean | Anonimizar PII antes de gravar |

> **Restrição:** Exatamente um dos campos `tenant`, `department`, `agente` ou `usuario` deve ser preenchido (CheckConstraint `exatamente_um_escopo_memoria` no banco + `clean()` na aplicação).

### MemoriaNota

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `tenant` | FK Tenant | Tenant dono da nota |
| `department` | FK Department | Departamento (opcional) |
| `agente` | FK AgentTemplate | Agente (opcional) |
| `usuario` | FK User | Usuário (opcional) |
| `tipo` | CharField | `fato`, `preferencia`, `regra`, `erro`, `correcao`, `procedimento` |
| `conteudo` | TextField | Conteúdo da nota |
| `confianca` | FloatField | Confiança 0.0-1.0 |
| `verificado` | Boolean | Nota verificada |
| `tags` | JSONField | Tags da nota |
| `entidades` | JSONField | Entidades para KG triples |
| `epochdb_id` | CharField | ID da memória no EpochDB (chave de correlação) |
| `superseded_by` | FK self | Nota que substitui esta (supersession) |
| `expirada` | Boolean | Nota expirada |
| `fonte` | CharField | `correcao_usuario`, `feedback_thumbs`, `dreaming`, `inferido`, `manual` |
| `sessao_origem` | FK AgentSession | Sessão de origem |

## Serviços de Sonho (Dreaming)

O dreaming é um processo offline que roda via Celery beat. Ele:

1. Analisa transcripts recentes (últimos 7 dias).
2. Busca notas existentes e procedimentos no EpochDB.
3. Chama o LLM com um prompt de dreaming para gerar correções, novas notas, consolidações, promoções e expirações.
4. Aplica mudanças via `EpochDB.propose()` (two-phase commit com `SymbolicValidator` opt-in).
5. Se `dreaming_revisao_humana=True`, mudanças vão para revisão humana (`aguardando_aprovacao`).

O orçamento de dreaming (`dreaming_budget_tokens`) é integrado ao `billing_byok` para rastrear custo por tenant. O job é abortado se o orçamento se esgotar.

## UI

| View | Descrição |
|------|-----------|
| `configuracao_memoria` | CRUD de configuração de memória por tenant/department/agente/usuario |
| `listar_memorias` | Listagem de notas semânticas armazenadas |
| `revisar_dreaming` | Revisão humana de mudanças propostas pelo dreaming (aprovar/rejeitar) |

## Benchmarks (CS329Z)

O app inclui benchmarks de memória agêntica baseados no CS329Z Lecture 7:

| Benchmark | Descrição | Critério de Aceite |
|-----------|-----------|-------------------|
| `LoCoMo` | Multi-hop recall | recall@5 ≥ 0.8 |
| `PersonaMem` | Preferências evolutivas | accuracy ≥ 0.75 |
| `LongMemEval-v2` | Recall de detalhes | recall@3 ≥ 0.85 |

## Evals de Memória

O módulo `observabilidade/evals_memoria.py` mede se memórias melhoram a qualidade do agente, comparando precisão antes e depois do dreaming.

## Isolamento Multi-Tenant

Toda memória é escopada por `tenant_id`. As funções `metadados_escopo()` e `filtros_escopo()` injetam `tenant_id` e `rag_namespace` em todas gravações e leituras, recusando (ValueError) qualquer tentativa de gravar ou buscar escopo divergente. Testes de isolamento verificam que o tenant A não acessa memórias do tenant B.

## Segurança

- **Gate fail-closed:** Sem política de IA ativa (`politica_ia.ativo == True`), toda operação de memória é bloqueada.
- **Isolamento por tenant:** `tenant_id` é injetado em todos os metadados e filtros.
- **Supersession por aplicação:** `supersede()` não é nativo no EpochDB; é implementado por aplicação (`update` com `_deleted` + `remember` com `superseded_by`).
- **Sem paginação nativa:** O EpochDB tem teto de `MAX_QUERY_K=50` resultados por chamada (1.14.x); paginação é feita por aplicação com `created_at` como cursor.
- **Score não público:** O EpochDB não expõe score de busca nos resultados síncronos; confia-se no campo `confianca` dos metadados.

## Configuração (settings)

Não há settings dedicados específicos do `memoria_agentica` além das configurações globais do EpochDB (`EPOCHDB_URL`, `EPOCHDB_STORAGE_DIR`, `EPOCHDB_TIMEOUT`, `EPOCHDB_TOKEN`, `RAG_EMBED_URL`, `RAG_EMBED_TOKEN`) e do `billing_byok` para orçamento de dreaming.

## Arquivos do App

| Arquivo | Responsabilidade |
|---------|----------------|
| `models.py` | `ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria` |
| `migrations/0001_initial.py` | Migration inicial dos 4 modelos |
| `admin.py` | Admin dos 4 modelos |
| `urls.py` | URLs de configuração, listagem e revisão de dreaming |
| `views.py` | Views de configuração, listagem de memórias e revisão de dreaming |
| `services/__init__.py` | Inicialização do pacote de serviços |
| `services/escopo.py` | `EscopoService.resolver_escopo()` |
| `services/epoch_adapter.py` | `EpochAdapter` — adaptador EpochDB 1.11.2 |
| `services/working_memory.py` | `WorkingMemory` — memória volátil de turno |
| `services/fachada.py` | `MemoriaService` — fachada com gate fail-closed |
| `services/rate_limit.py` | Rate limit por sessão (Redis) |
| `services/file_lock.py` | Lock exclusivo por caminho (`fcntl.flock`) |
| `tasks.py` | `dreaming_run` — Celery task de dreaming offline |
| `services/validadores_lcag.py` | `SymbolicValidator` — validadores simbólicos para dreaming |
| `templates/dreaming_prompt.txt` | Template de prompt de dreaming |
| `templates/memoria_agentica/configuracao.html` | UI de configuração de memória |
| `templates/memoria_agentica/listar_memorias.html` | UI de listagem de memórias |
| `templates/memoria_agentica/revisar_dreaming.html` | UI de revisão de dreaming |
| `tests/test_isolamento.py` | Testes de isolamento multi-tenant |
| `tests/test_escopo.py` | Testes de constraint de exatamente um escopo |
| `tests/test_epoch_adapter.py` | Testes unitários de `EpochAdapter` |
| `tests/test_gate_politica_ia.py` | Testes de gate fail-closed de política de IA |
| `README.md` | Este documento |

## Testes

```bash
python -m pytest -q memoria_agentica/tests/
```

## Rastreabilidade

Todo arquivo `.py` tem a linha `# TRACE: 008-alta-coesao-baixo-acoplamento | ...` conforme `TR001`. A rastreabilidade é validada por `scripts/validate_traceability.py`.

## Exemplos de Uso

### Configurar memória para um tenant
```python
from multi_tenant.models import Tenant, Department
from memoria_agentica.models import ConfiguracaoMemoria

tenant = Tenant.objects.get(name="Empresa Demo")
dept = Department.objects.get(tenant=tenant, name="Vendas")

config = ConfiguracaoMemoria.objects.create(
    tenant=tenant,
    department=dept,
    working_habilitado=True,
    episodic_habilitado=True,
    semantic_habilitado=True,
    procedural_habilitado=True,
    dreaming_habilitado=True,
    dreaming_frequencia="diario",
    dreaming_revisao_humana=True,
    dreaming_budget_tokens=50000,
    retencao_episodios_dias=90,
    retencao_notas_dias=365,
    anonimizar_dados_sensiveis=True,
)
```

### Injetar memória no system prompt
```python
from memoria_agentica.services.fachada import MemoriaService

contexto = {
    "tenant_id": str(tenant.id),
    "department_id": str(dept.id),
    "agente_id": str(agente.id),
    "usuario_id": str(usuario.id),
    "sessao_id": str(sessao.id),
    "query": "qual é a preferência do usuário?",
}

servico = MemoriaService(contexto=contexto)
memoria = servico.injetar_contexto()
# Retorna string com notas de confiança ≥ 0.3 para injetar no system prompt
```

### Armazenar uma nota semântica
```python
servico.armazenar_nota(
    nota={
        "tipo": "preferencia",
        "conteudo": "O usuário prefere relatórios em formato Excel com coluna de desconto",
        "confianca": 0.8,
        "tags": ["vendas", "relatorio", "excel"],
        "fonte": "correcao_usuario",
        "metadados": {"sessao_id": str(sessao.id)},
    },
    contexto=contexto,
)
```
