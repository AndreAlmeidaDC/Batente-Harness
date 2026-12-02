# Data Delta — memoria_agentica

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`

## 1. Modelos novos

### `ConfiguracaoMemoria`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Sim | — | Escopo: tenant |
| department | FK(Department) | Sim | — | Escopo: department |
| agente | FK(AgentTemplate) | Sim | — | Escopo: agente |
| usuario | FK(User) | Sim | — | Escopo: usuario |
| working_habilitado | BooleanField | Não | `True` | Camada Working habilitada |
| episodic_habilitado | BooleanField | Não | `True` | Camada Episodic habilitada |
| semantic_habilitado | BooleanField | Não | `True` | Camada Semantic habilitada |
| procedural_habilitado | BooleanField | Não | `True` | Camada Procedural habilitada |
| compartilhar_com_superiores | BooleanField | Não | `True` | Compartilhar com superiores |
| compartilhar_com_inferiores | BooleanField | Não | `False` | Compartilhar com inferiores |
| permitir_memoria_entre_usuarios | BooleanField | Não | `False` | Opt-in: memória entre usuários |
| dreaming_habilitado | BooleanField | Não | `True` | Dreaming habilitado |
| dreaming_frequencia | CharField | Não | `diario` | `diario` \| `semanal` \| `manual` |
| dreaming_revisao_humana | BooleanField | Não | `True` | Revisão humana de mudanças do dreaming |
| dreaming_budget_tokens | IntegerField | Não | `50000` | Orçamento de tokens por job de dreaming |
| max_notas_por_escopo | IntegerField | Não | `1000` | Limite de notas por escopo |
| max_episodios_por_sessao | IntegerField | Não | `100` | Limite de episódios por sessão |
| retencao_episodios_dias | IntegerField | Não | `90` | Retenção de episódios em dias |
| retencao_notas_dias | IntegerField | Não | `365` | Retenção de notas em dias |
| anonimizar_dados_sensiveis | BooleanField | Não | `True` | Anonimizar PII antes de gravar |
| criado_em | DateTimeField | Não | `auto_now_add` | |
| atualizado_em | DateTimeField | Não | `auto_now` | |

**Constraint (CheckConstraint):** `exatamente_um_escopo_memoria` — soma de campos não-nulos (tenant, department, agente, usuario) deve ser igual a 1.
**Validação `clean()`:** Mesma regra na camada de aplicação.

Índices: `(tenant, ativo)` implícito via FK.

### `MemoriaNota`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Não | — | Tenant dono da nota |
| department | FK(Department) | Sim | — | Departamento (opcional) |
| agente | FK(AgentTemplate) | Sim | — | Agente (opcional) |
| usuario | FK(User) | Sim | — | Usuário (opcional) |
| tipo | CharField | Não | — | `fato` \| `preferencia` \| `regra` \| `erro` \| `correcao` \| `procedimento` |
| conteudo | TextField | Não | — | Conteúdo da nota |
| confianca | FloatField | Não | `0.5` | Confiança 0.0-1.0 |
| verificado | BooleanField | Não | `False` | Nota verificada |
| tags | JSONField | Não | `list` | Tags da nota |
| entidades | JSONField | Não | `list` | Entidades para KG triples |
| epochdb_id | CharField(64) | Sim | — | ID da memória no EpochDB (chave de correlação) |
| superseded_by | FK("self") | Sim | — | Nota que substitui esta (supersession por app) |
| expirada | BooleanField | Não | `False` | Nota expirada |
| fonte | CharField | Não | — | `correcao_usuario` \| `feedback_thumbs` \| `dreaming` \| `inferido` \| `manual` |
| sessao_origem | FK("agente_runtime.AgentSession") | Sim | — | Sessão de origem |
| criado_em | DateTimeField | Não | `auto_now_add` | |
| atualizado_em | DateTimeField | Não | `auto_now` | |
| expira_em | DateTimeField | Sim | — | Data de expiração |

### `DreamingJob`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Não | — | Tenant do job |
| department | FK(Department) | Sim | — | Departamento (opcional) |
| agente | FK(AgentTemplate) | Sim | — | Agente (opcional) |
| usuario | FK(User) | Sim | — | Usuário (opcional) |
| status | CharField | Não | — | `pendente` \| `rodando` \| `concluido` \| `falhou` \| `aguardando_aprovacao` |
| sessoes_analisadas | IntegerField | Não | `0` | |
| notas_criadas | IntegerField | Não | `0` | |
| notas_corrigidas | IntegerField | Não | `0` | |
| notas_consolidadas | IntegerField | Não | `0` | |
| notas_promovidas | IntegerField | Não | `0` | |
| notas_expiradas | IntegerField | Não | `0` | |
| procedimentos_extraidos | IntegerField | Não | `0` | |
| representacoes_atualizadas | IntegerField | Não | `0` | |
| tokens_consumidos | IntegerField | Não | `0` | |
| iniciado_em | DateTimeField | Sim | — | |
| concluido_em | DateTimeField | Sim | — | |
| erro | TextField | Sim | — | |
| criado_em | DateTimeField | Não | `auto_now_add` | |
| mudancas_propostas | JSONField | Sim | — | Mudanças propostas para revisão humana |
| aprovado_por | FK(User) | Sim | — | Usuário que aprovou |
| aprovado_em | DateTimeField | Sim | — | |

### `SessaoMemoria`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| session | FK("agente_runtime.AgentSession") | Não | — | Sessão vinculada |
| nota | FK(MemoriaNota) | Sim | — | Nota usada/criada (opcional) |
| procedimento_id | CharField(64) | Sim | — | ID do EpochDB SKILL (opcional) |
| acao | CharField | Não | — | `lida` \| `criada` \| `corrigida` \| `verificada` \| `rejeitada` \| `promovida` \| `expirada` |
| timestamp | DateTimeField | Não | `auto_now_add` | |

## 2. Modelos alterados

Nenhum modelo existente é alterado. Todos os 4 modelos são novos.

## 3. Migrações necessárias

1. `0001_initial.py` — Criar `ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria`
2. Nenhuma migration de dados (tabelas novas, sem dados existentes)

## 4. Índices e constraints

- `ConfiguracaoMemoria`: CheckConstraint `exatamente_um_escopo_memoria` (soma de não-nulos == 1)
- `MemoriaNota`: índice implícito via FKs (tenant, department, agente, usuario)
- `DreamingJob`: índice implícito via FKs
- `SessaoMemoria`: índice implícito via FK `session`

## 5. Observações

- `ConfiguracaoMemoria` exige exatamente um escopo preenchido (defesa em profundidade: CheckConstraint no banco + `clean()` na aplicação).
- `MemoriaNota.epochdb_id` é a chave de correlação com o EpochDB (fonte da verdade).
- Toda gravação acontece primeiro no EpochDB; o espelho Django é criado em seguida dentro de `transaction.atomic()`.
- Se o EpochDB estiver indisponível, a gravação falha (fail-closed).
- `dreaming_budget_tokens` conectado a `billing_byok` para rastrear custo por tenant/agente.
