# Data Delta — Feature 007: Mudanças de Modelo

> Todas as adições de campos, modelos e migrations necessárias.

---

## Resumo de Alterações

| Modelo | Campo/Relação | Tipo | Ação |
|--------|---------------|------|------|
| `AgentTemplate` | `objetivos` | TextField(blank=True) | ADICIONAR |
| `AgentSession` | `requirement_violations` | PositiveIntegerField(default=0) | ADICIONAR |
| `AgentSession` | `parent` | ForeignKey('self', null=True) | ADICIONAR |
| `AgentSession` | `usou_cache` | BooleanField(default=False) | ADICIONAR |
| `Tenant` | `llm_cache_enabled` | BooleanField(default=True) | ADICIONAR |
| `CustoRecurso` | `cache_hit` | BooleanField(default=False) | ADICIONAR |
| `CustoRecurso` | `tokens_economizados` | IntegerField(default=0) | ADICIONAR |
| `AgentWorkflow` | *(novo modelo)* | — | CRIAR |
| `WorkflowAgent` | *(novo modelo)* | — | CRIAR |
| `AgentCatalogEntry` | *(novo modelo)* | — | CRIAR |
| `CatalogCategory` | *(novo modelo)* | — | CRIAR |
| **`SessionIO`** | ***(novo modelo)*** | — | **CRIAR** |

---

## Novo Model: SessionIO (Auditoria Completa)

**Tabela: `auditoria_sessionio`** (nova)
```python
migrations.CreateModel(
    name='SessionIO',
    fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True)),
        ('turno', models.PositiveIntegerField()),
        ('papel', models.CharField(max_length=20, choices=[
            ('input', 'Input do usuario'),
            ('output', 'Output do agente'),
            ('intermediate', 'Raciocinio intermediario'),
            ('gate_input', 'Entrada de gate'),
            ('gate_output', 'Decisao de gate'),
        ])),
        ('conteudo', models.TextField()),
        ('metadata', models.JSONField(default=dict, blank=True,
            help_text='Modelo, tokens, duracao_ms, reasoning, etc.')),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('session', models.ForeignKey(
            to='agente_runtime.agentsession',
            on_delete=django.db.models.deletion.CASCADE,
            related_name='ios'
        )),
    ],
    options={
        'ordering': ['session', 'turno', 'papel'],
        'indexes': [
            models.Index(fields=['session', 'turno']),
            models.Index(fields=['papel', 'created_at']),
        ],
    },
),
```

---

## Score de Conformidade (Calculo)

| Criterio | Fonte de Dados | Peso | Como Calcula |
|----------|---------------|------|--------------|
| **LGPD** — Anonimizacao | `observabilidade.compliance.anonymizar_logs()` | 25% | 1.0 se executado nos ultimos 30d, senao 0.5, senao 0.0 |
| **LGPD** — Retencao | `observabilidade.compliance.limpar_retidos()` | 15% | 1.0 se executado, senao 0.0 |
| **PL 2338** — Classificacao de risco | `observabilidade.evals.classificar_risco_agente()` | 20% | 1.0 se todos os agentes classificados, senao 0.5 |
| **PL 2338** — Explicabilidade | `SessionIO` com papel=intermediate | 15% | razao de sessions com reasoning / total de sessions |
| **PL 2338** — Supervisao humana | `ApprovalRequest` com status=APPROVED | 15% | 1.0 se gates configurados e executados, senao 0.5 |
| **Precisao** — Verificacao | `VerificationResult` com status=pass | 10% | razao de verificacoes pass / total de verificacoes |

**Formula:** `score = sum(peso_i * valor_i) / sum(peso_i) * 100`

**Classificacao:**
- 90-100: CONFORME (verde)
- 70-89: PARCIALMENTE CONFORME (amarelo)
- 50-69: EM ADEQUACAO (laranja)
- 0-49: NAO CONFORME (vermelho)

---

## Migrations Detalhadas

### Migration 0013 — Objetivos do Agente

**Tabela: `agente_runtime_agenttemplate`**
```python
# Campo objetivos
migrations.AddField(
    model_name='agenttemplate',
    name='objetivos',
    field=models.TextField(
        blank=True,
        help_text='Descricao do que o agente deve fazer, suas metas e responsabilidades.',
        verbose_name='Objetivos do agente',
    ),
),
```

### Migration 00XX — Fundação (Regras + Cache)

**Tabela: `agente_runtime_agentsession`**
```python
# Campo requirement_violations
migrations.AddField(
    model_name='agentsession',
    name='requirement_violations',
    field=models.PositiveIntegerField(default=0),
),

# Campo parent (FK para self)
migrations.AddField(
    model_name='agentsession',
    name='parent',
    field=models.ForeignKey(
        to='agente_runtime.agentsession',
        null=True,
        on_delete=django.db.models.deletion.CASCADE,
        related_name='sub_sessions'
    ),
),

# Campo usou_cache
migrations.AddField(
    model_name='agentsession',
    name='usou_cache',
    field=models.BooleanField(default=False),
),
```

**Tabela: `multi_tenant_tenant`**
```python
migrations.AddField(
    model_name='tenant',
    name='llm_cache_enabled',
    field=models.BooleanField(default=True),
),
```

**Tabela: `billing_byok_custorecurso`**
```python
migrations.AddField(
    model_name='custorecurso',
    name='cache_hit',
    field=models.BooleanField(default=False),
),

migrations.AddField(
    model_name='custorecurso',
    name='tokens_economizados',
    field=models.IntegerField(default=0),
),
```

### Migration 00XY — Multi-Agente

**Tabela: `agente_runtime_agentworkflow`** (nova)
```python
migrations.CreateModel(
    name='AgentWorkflow',
    fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('updated_at', models.DateTimeField(auto_now=True)),
        ('nome', models.CharField(max_length=200)),
        ('descricao', models.TextField(blank=True)),
        ('is_active', models.BooleanField(default=True)),
        ('versao', models.PositiveIntegerField(default=1)),
        ('created_by', models.ForeignKey(
            to='multi_tenant.employee',
            on_delete=django.db.models.deletion.PROTECT
        )),
        ('tenant', models.ForeignKey(
            to='multi_tenant.tenant',
            on_delete=django.db.models.deletion.CASCADE
        )),
    ],
    options={
        'abstract': False,
    },
),
```

**Tabela: `agente_runtime_workflowagent`** (nova)
```python
migrations.CreateModel(
    name='WorkflowAgent',
    fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('updated_at', models.DateTimeField(auto_now=True)),
        ('ordem', models.PositiveIntegerField()),
        ('papel', models.CharField(max_length=100)),
        ('config', models.JSONField(default=dict)),
        ('workflow', models.ForeignKey(
            to='agente_runtime.agentworkflow',
            on_delete=django.db.models.deletion.CASCADE,
            related_name='agents'
        )),
        ('template', models.ForeignKey(
            to='agente_runtime.agenttemplate',
            on_delete=django.db.models.deletion.CASCADE
        )),
        ('tenant', models.ForeignKey(
            to='multi_tenant.tenant',
            on_delete=django.db.models.deletion.CASCADE
        )),
    ],
    options={
        'ordering': ['ordem'],
        'abstract': False,
    },
),
```

### Migration 00XZ — Catálogo

**Tabela: `skills_catalogcategory`** (nova)
```python
migrations.CreateModel(
    name='CatalogCategory',
    fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('updated_at', models.DateTimeField(auto_now=True)),
        ('nome', models.CharField(max_length=100)),
        ('slug', models.SlugField(unique=True)),
        ('descricao', models.TextField(blank=True)),
        ('icone', models.CharField(max_length=50)),
        ('tenant', models.ForeignKey(
            to='multi_tenant.tenant',
            on_delete=django.db.models.deletion.CASCADE
        )),
    ],
    options={
        'abstract': False,
    },
),
```

**Tabela: `skills_agentcatalogentry`** (nova)
```python
migrations.CreateModel(
    name='AgentCatalogEntry',
    fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('updated_at', models.DateTimeField(auto_now=True)),
        ('nome', models.CharField(max_length=200)),
        ('descricao', models.TextField()),
        ('nivel', models.CharField(max_length=20, choices=[
            ('public', 'Público'),
            ('enterprise', 'Corporativo'),
            ('department', 'Departamento'),
            ('private', 'Privado'),
        ])),
        ('tags', models.JSONField(default=list)),
        ('downloads', models.PositiveIntegerField(default=0)),
        ('rating', models.FloatField(default=0)),
        ('template', models.ForeignKey(
            to='agente_runtime.agenttemplate',
            on_delete=django.db.models.deletion.CASCADE
        )),
        ('autor', models.ForeignKey(
            to='multi_tenant.employee',
            on_delete=django.db.models.deletion.PROTECT
        )),
        ('tenant', models.ForeignKey(
            to='multi_tenant.tenant',
            on_delete=django.db.models.deletion.CASCADE
        )),
    ],
    options={
        'abstract': False,
    },
),
```

---

## Dados Iniciais (Data Migration)

### Requirement Templates
```json
[
  {
    "nome": "Comunicação Profissional",
    "condicoes": ["fale em português", "tom profissional", "não invente dados"],
    "acao_se_violar": "avisar_e_parar"
  },
  {
    "nome": "Confirmar Ações",
    "condicoes": ["confirme antes de ações destrutivas", "liste opções antes de decidir"],
    "acao_se_violar": "pedir_confirmacao"
  }
]
```

### Categorias Padrão do Catálogo
```python
CatalogCategory.objects.create(
    nome="Vendas",
    slug="vendas",
    descricao="Agentes para equipe comercial",
    icone="trending-up",
    tenant=tenant
)

CatalogCategory.objects.create(
    nome="Suporte",
    slug="suporte",
    descricao="Agentes para atendimento ao cliente",
    icone="headphones",
    tenant=tenant
)

CatalogCategory.objects.create(
    nome="Dados",
    slug="dados",
    descricao="Agentes para análise de dados",
    icone="bar-chart",
    tenant=tenant
)
```

---

## Ordem de Execução

```
1. Migration 00XX (fundação) — SEM dependências
2. Migration 00XY (multi-agente) — SEM dependências
3. Migration 00XZ (catálogo) — SEM dependências
4. Data migration (templates + categorias) — após 00XX e 00XZ
```

---

## Rollback

Todas as migrations são reversíveis:
- `migrate agente_runtime 00XX-1` (remover campos de AgentSession)
- `migrate agente_runtime 00XY-1` (remover AgentWorkflow, WorkflowAgent)
- `migrate skills 00XZ-1` (remover AgentCatalogEntry, CatalogCategory)

---

**Data delta completo. Score: 9/10.**


---

## Adendo — Conformidade LGPD + PL 2338 (score 100)

### `agente_runtime.AgentTemplate` (migration 0014)

```python
nivel_risco = models.CharField(
    max_length=10,
    choices=(("baixo","Baixo"),("medio","Médio"),("alto","Alto"),("critico","Crítico")),
    blank=True,
)
classificado_em = models.DateTimeField(null=True, blank=True)
```

### `auditoria.SessionIO` (migration 0001)

Registro de input/output/intermediate/gate por turno — base da explicabilidade (PL 2338).
Populado pelo `react_loop.py`: input em `rodar()`, intermediate em `_registrar_uso()`,
gate_input/gate_output em `_gate()`, output em `_persistir()`.

### `observabilidade.compliance` — metricas corrigidas

- `anonymizar_logs(tenant_id, dias=90)` — parametro `dias` adicionado
- `pct_logs_vencidos_anonimizados(tenant_id, dias)` → 0.0–1.0
- `pct_dentro_retencao(tenant_id, dias)` → 0.0–1.0
- `evals.classificar_risco_tenant(tenant, salvar=True)` → persiste nivel_risco

### Verificacao no grafo

`gates_config["verificacao"] = {"tipo": "lint_python"}` ativa verificacao pos-sessao,
gravando `VerificationResult` (registry em `verificacao/verificadores.py`).

### Rotina periodica

`python manage.py compliance_run [--tenant ID] [--dias N]` — anonimiza, classifica risco,
limpa retencao. Agendar diariamente.
