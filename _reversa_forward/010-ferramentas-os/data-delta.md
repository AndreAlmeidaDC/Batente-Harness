# Data Delta — ferramentas_os

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`

## 1. Modelos novos

### `RaizAutorizada`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Não | — | Tenant dono da raiz |
| department | FK(Department) | Sim | — | Departamento (opcional, escopo funcional) |
| caminho_absoluto | CharField(500) | Não | — | Caminho absoluto da raiz no FS |
| modo | CharField | Não | `leitura` | `leitura` \| `leitura_escrita` |
| ativo | BooleanField | Não | `True` | Raiz ativa ou inativa |
| tamanho_max_arquivo_mb | IntegerField | Não | `50` | Limite de tamanho por arquivo em MB |
| profundidade_max | IntegerField | Não | `5` | Profundidade máxima de recursão em listagem |
| contagem_max_listagem | IntegerField | Não | `1000` | Máximo de itens retornados em `listar_diretorio` |
| criado_por | FK(User) | Não | — | Usuário que cadastrou a raiz |
| criado_em | DateTimeField | Não | `auto_now_add` | Timestamp de criação |

Índices: `(tenant, ativo)`, `(tenant, department, ativo)`.

### `PacoteMudancas`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Não | — | Tenant do pacote |
| department | FK(Department) | Sim | — | Departamento (opcional) |
| agente | FK(AgentTemplate) | Não | — | Agente que gerou o pacote |
| session | FK(AgentSession) | Não | — | Sessão de origem |
| status | CharField | Não | `rascunho` | `rascunho` \| `pronto` \| `aprovado` \| `aplicado` \| `rejeitado` \| `expirado` |
| hash_pacote | CharField(64) | Não | — | Hash SHA-256 das operações do pacote |
| criado_em | DateTimeField | Não | `auto_now_add` | |
| expira_em | DateTimeField | Sim | — | Expiração do pacote (se não aprovado) |
| aprovado_por | FK(User) | Sim | — | Usuário que aprovou |
| aprovado_em | DateTimeField | Sim | — | Timestamp de aprovação |

### `OperacaoArquivo`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| pacote | FK(PacoteMudancas) | Não | — | Pacote pai (related_name=`operacoes`) |
| tool_nome | CharField(64) | Não | — | Nome da tool `os_arquivo` |
| acao | CharField | Não | — | `criar` \| `sobrescrever` \| `mover` \| `renomear` \| `copiar` \| `excluir` \| `editar` |
| caminho_origem | CharField(500) | Sim | — | Caminho de origem |
| caminho_destino | CharField(500) | Sim | — | Caminho de destino |
| hash_antes | CharField(64) | Sim | — | SHA-256 do arquivo antes da operação |
| hash_depois | CharField(64) | Sim | — | SHA-256 do arquivo após a operação |
| preview | TextField | Não | — | Pré-visualização da mudança |
| risco | CharField | Não | `medio` | `baixo` \| `medio` \| `alto` |
| requer_aprovacao | BooleanField | Não | `True` | Se requer aprovação humana |
| status | CharField | Não | `pendente` | `pendente` \| `aplicado` \| `falhou` \| `revertido` |
| resultado | JSONField | Sim | — | Resultado da execução |
| executado_em | DateTimeField | Sim | — | Timestamp de execução |

### `FileOperationLog`

| Campo | Tipo | Nulo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| id | UUID | Não | `uuid4` | PK |
| tenant | FK(Tenant) | Não | — | `db_index=True` para auditoria rápida por tenant |
| operacao | FK(OperacaoArquivo) | Não | — | Operação associada |
| path_origem | CharField(500) | Não | — | Caminho de origem |
| path_destino | CharField(500) | Sim | — | Caminho de destino |
| hash_antes | CharField(64) | Não | — | SHA-256 antes |
| hash_depois | CharField(64) | Sim | — | SHA-256 depois |
| operador | CharField(128) | Não | — | Usuário/agente que executou |
| timestamp | DateTimeField | Não | `auto_now_add` | `db_index=True` |
| revertido | BooleanField | Não | `False` | Se a operação foi revertida |

Índice composto: `(tenant, timestamp)` nome `fileop_tenant_ts_idx`.

## 2. Modelos alterados

Nenhum modelo existente é alterado. Todos os 4 modelos são novos.

## 3. Migrações necessárias

1. `0001_initial.py` — Criar `RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog`
2. Nenhuma migration de dados (tabelas novas, sem dados existentes)

## 4. Índices e constraints

- `RaizAutorizada`: `(tenant, ativo)`, `(tenant, department, ativo)`
- `FileOperationLog`: `(tenant, timestamp)` composto
- Nenhum `UniqueConstraint` além de PKs automáticas

## 5. Observações

- `tenant_id` é desnormalizado em `FileOperationLog` (não apenas via FK indireta) para consultas de auditoria rápidas por tenant sem JOIN.
- Todos os caminhos são validados por `resolver_caminho()` antes de qualquer gravação — nunca paths arbitrários.
- A quarentena é limpa por `observabilidade.compliance.limpar_retidos()` após 30 dias (integração existente).
