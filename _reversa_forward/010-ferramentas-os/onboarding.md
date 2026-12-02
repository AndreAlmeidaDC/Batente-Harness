# Onboarding — ferramentas_os

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`

Passo a passo executável para um humano testar a feature pela primeira vez.

## 1. Pré-requisitos

- Ambiente com Django rodando (`python manage.py runserver` ou Docker Compose)
- Redis disponível (já no `docker-compose.yml`)
- Banco PostgreSQL com migrations aplicadas
- Usuário com permissões de super_admin ou departamento com `RaizAutorizada` cadastrada

## 2. Passos

### 2.1. Aplicar migrations

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

Verifique que não há migrations pendentes e que as 4 novas tabelas foram criadas.

### 2.2. Cadastrar uma `RaizAutorizada`

Via admin Django ou UI de raízes autorizadas (a ser construída na Fase 4):

```python
from multi_tenant.models import Tenant, Department
from ferramentas.models import RaizAutorizada

tenant = Tenant.objects.get(name="Empresa Demo")
dept = Department.objects.get(tenant=tenant, name="TI")

raiz = RaizAutorizada.objects.create(
    tenant=tenant,
    department=dept,
    caminho_absoluto="/sandbox/empresa_demo",
    modo="leitura_escrita",
    tamanho_max_arquivo_mb=50,
    profundidade_max=5,
    contagem_max_listagem=1000,
    criado_por=<usuario_admin>,
)
```

### 2.3. Testar uma tool de leitura (sem aprovação)

```bash
python manage.py shell
```

```python
from ferramentas.services import resolver_caminho
from django.contrib.auth.models import User

contexto = {"tenant_id": str(tenant.id), "department_id": str(dept.id)}
caminho = resolver_caminho("arquivo_teste.txt", contexto)
# Resultado: Path("/sandbox/empresa_demo/arquivo_teste.txt")
```

### 2.4. Testar uma tool de escrita (com aprovação)

1. Agente chama `escrever_arquivo` com `{ caminho: "relatorio.txt", conteudo: "...", modo: "criar" }`
2. Sistema gera `PacoteMudancas` (status=`pronto`) + `OperacaoArquivo` (status=`pendente`)
3. Usuário recebe card inline no chat (HTMX) com [Aprovar] [Rejeitar] [Ver conteúdo]
4. Após aprovação, sistema aplica com lock + anti-TOCTOU (`hash_antes` verificado)
5. `PacoteMudancas.status` → `aplicado`, `OperacaoArquivo.status` → `aplicado`

### 2.5. Testar exclusão com quarentena

1. Agente chama `excluir_arquivo` com `{ caminho: "relatorio.txt" }`
2. Arquivo é movido para `_quarentena/<timestamp>/relatorio.txt`
3. Arquivo NÃO é apagado definitivamente
4. Usuário pode restaurar via `restaurar_da_quarentena`

### 2.6. Testar rate limit

Execute mais de 60 operações em menos de 60s na mesma sessão. A 61ª operação deve levantar `PermissaoNegada` + gravar `SecurityEvent`.

### 2.7. Testar fail-closed (sem política de IA ativa)

1. Remova/desative a política de IA do tenant (`politica_ia.ativo = False`)
2. Tente chamar qualquer tool `os_arquivo`
3. Operação deve ser bloqueada (fail-closed)

## 3. Gateways de CI

Após implementar, rodar os gates obrigatórios:

```bash
ruff check .
ruff format --check ferramentas/ scripts/ conftest.py manage.py
python manage.py makemigrations --check --dry-run
python -m pytest -q ferramentas/tests/
python scripts/validate_traceability.py --sync
```

## 4. Limpeza

- `data/` é ignorado no `.gitignore` e `.dockerignore` (estado runtime fora do Git/imagem)
- Quarentena é limpa por `limpar_retidos()` após 30 dias
