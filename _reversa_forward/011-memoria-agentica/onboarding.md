# Onboarding — memoria_agentica

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`

Passo a passo executável para um humano testar a feature pela primeira vez.

## 1. Pré-requisitos

- Ambiente com Django rodando (`python manage.py runserver` ou Docker Compose)
- EpochDB disponível (modo embarcado em dev/teste, ou serviço `epochdb` no Compose para produção)
- Celery + celery-beat configurados (já no Compose)
- Banco PostgreSQL com migrations aplicadas
- Usuário com permissões de super_admin ou departamento com `ConfiguracaoMemoria` cadastrada
- Política de IA ativa para o tenant (`politica_ia.ativo == True`)

## 2. Passos

### 2.1. Aplicar migrations

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

Verifique que não há migrations pendentes e que as 4 novas tabelas foram criadas.

### 2.2. Configurar memória por escopo

Via admin Django ou UI de configuração (a ser construída na Fase 7):

```python
from multi_tenant.models import Tenant, Department
from memoria_agentica.models import ConfiguracaoMemoria

tenant = Tenant.objects.get(name="Empresa Demo")
dept = Department.objects.get(tenant=tenant, name="TI")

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

**Importante:** Exatamente um campo de escopo (tenant, department, agente ou usuario) deve ser preenchido. O banco rejeita mais de um via CheckConstraint.

### 2.3. Verificar gate fail-closed (sem política de IA ativa)

1. Desative a política de IA do tenant (`politica_ia.ativo = False`)
2. Tente injetar ou gravar memória
3. A operação deve ser bloqueada (fail-closed): `injetar_contexto` retorna vazio, nenhuma gravação acontece

### 2.4. Testar injeção de memória no system prompt

1. Ative a política de IA do tenant
2. Crie uma nota de memória semântica com confiança ≥ 0.3
3. Inicie uma nova sessão do agente
4. Verifique que o system prompt inclui a nota injetada via `get_hot_summary_snapshot()`

```python
from memoria_agentica.services import MemoriaService

contexto = {
    "tenant_id": str(tenant.id),
    "department_id": str(dept.id),
    "agente_id": str(agente.id),
    "sessao_id": str(sessao.id),
}

memoria_injetada = MemoriaService.injetar_contexto(contexto)
# Deve conter notas de confiança ≥ 0.3
assert "confiança" in memoria_injetada.lower() or "memória" in memoria_injetada.lower()
```

### 2.5. Testar captura de correção (feedback 👎)

1. Usuário envia correção no chat: "O relatório deve ter coluna de desconto"
2. Sistema detecta correção e cria `MemoriaNota` (tipo=correcao, confiança=0.7)
3. Na próxima sessão, a nota aparece no system prompt (camada 3, não promovida pois 0.7 < 0.8)

### 2.6. Testar dreaming (offline)

1. Execute a task do dreaming manualmente:
   ```python
   from memoria_agentica.services import dreaming_run
   job = dreaming_run(tenant_id=str(tenant.id))
   ```
2. Verifique que `DreamingJob` foi criado com status=`concluido`
3. Verifique métricas: `sessoes_analisadas`, `notas_criadas`, `tokens_consumidos`

### 2.7. Testar isolamento multi-tenant

1. Crie memórias para tenant A e tenant B
2. Como tenant A, busque memórias
3. Verifique que apenas memórias do tenant A são retornadas

### 2.8. Testar retenção e expiração

1. Crie uma nota com confiança < 0.3 não verificada
2. Execute o dreaming
3. Verifique que a nota é marcada como expirada

### 2.9. Gateways de CI

Após implementar, rodar os gates obrigatórios:

```bash
ruff check .
ruff format --check memoria_agentica/ scripts/ conftest.py manage.py
python manage.py makemigrations --check --dry-run
python -m pytest -q memoria_agentica/tests/
python scripts/validate_traceability.py --sync
```

### 2.10. Limpeza

- `data/` é ignorado no `.gitignore` e `.dockerignore` (estado runtime fora do Git/imagem)
- `celery-beat` deve estar ativo no `docker-compose.yml` para o dreaming rodar automaticamente
- Memórias expiradas são limpas pelo dreaming (retenção configurável por camada)
