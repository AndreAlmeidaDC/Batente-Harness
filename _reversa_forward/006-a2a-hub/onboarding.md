# Onboarding: A2A Hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`

## Pré-requisitos

- Servidor rodando em `127.0.0.1:8000`
- Login: `demo` / `admin123`
- a2a-sdk instalado: `pip install a2a-sdk`

## Passo 1: Instalar a2a-sdk

```bash
& ".venv\Scripts\pip.exe" install a2a-sdk
```

## Passo 2: Rodar migrations

```bash
& ".venv\Scripts\python.exe" manage.py makemigrations a2a_hub
& ".venv\Scripts\python.exe" manage.py migrate
```

## Passo 3: Acessar A2A Hub

1. Acesse `http://127.0.0.1:8000/a2a/`
2. Clique em "Novo Agente" no sidebar
3. Preencha um card local de teste:
   - Nome: "Agente de Teste"
   - Descrição: "Agente para testes A2A"
   - Endpoint: `http://localhost:9999/a2a`
   - Auth: Nenhuma
   - Skills: `[{"id": "teste", "name": "Teste", "description": "Skill de teste", "tags": ["teste"]}]`

## Passo 4: Testar delegação

1. Na lista, clique no agente criado
2. Clique "Testar Conexão"
3. Verifique audit log em `/admin/a2a_hub/a2adelegationlog/`

## Passo 5: Rodar testes

```bash
& ".venv\Scripts\python.exe" -m pytest a2a_hub/tests/ --tb=short
```

## URLs importantes

| URL | Descrição |
|-----|-----------|
| `/a2a/` | Lista de agentes A2A |
| `/a2a/novo/` | Criar novo agente |
| `/a2a/<uuid>/` | Detalhes do agente |
| `/a2a/<uuid>/editar/` | Editar agente |
| `/a2a/<uuid>/toggle/` | Ativar/desativar |
| `/admin/a2a_hub/` | Django admin |
