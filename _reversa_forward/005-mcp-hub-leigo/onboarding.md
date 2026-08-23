# Onboarding: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`

## Pré-requisitos

- Harness rodando em `127.0.0.1:8000`
- Login: `demo` / `admin123` (Super Admin)
- Tenant "Empresa Demo" ativa
- LLM configurado (HARNESS_DEFAULT_PROVIDER + HARNESS_DEFAULT_MODEL) para testar copilot

## Passo 1: Migration

```powershell
& ".venv\Scripts\python.exe" manage.py makemigrations mcp_hub
& ".venv\Scripts\python.exe" manage.py migrate
```

## Passo 2: Seed de presets

```powershell
& ".venv\Scripts\python.exe" manage.py seed_mcp_presets
```

Verificar que 26 presets agora têm config_fields:
```powershell
& ".venv\Scripts\python.exe" -c "from mcp_hub.models import McpPreset; print(sum(1 for p in McpPreset.objects.all() if p.config_fields))"
```
Resultado esperado: `26`

## Passo 3: Testar wizard com help_text

1. Acesse `http://127.0.0.1:8000/mcp/`
2. Clique "Instalar" no preset **Gmail**
3. Verifique que o formulário mostra:
   - Campo "Chave da API" com `help_text`
   - Link clicável "Como obter esta chave" apontando para Gmail API Console
4. Clique no link — deve abrir a página do Google Cloud
5. Cole uma chave API falsa `test-key-123`
6. Clique "Ativar Gmail"
7. Verifique que o connector foi criado

## Passo 4: Testar copilot (com LLM)

1. Acesse `http://127.0.0.1:8000/mcp/`
2. No campo de busca, digite: `quero conectar meu Gmail`
3. Verifique que o copilot:
   - Identifica o preset "Gmail"
   - Mostra preview com campos preenchidos
   - Pede a chave API
4. Clique "Confirmar" — deve ir para o formulário de ativação

## Passo 5: Testar busca sem LLM

1. Sem LLM configurado, acesse `/mcp/`
2. Digite `gmail` no campo de busca
3. Verifie que busca por nome e retorna "Gmail"

## Passo 6: Verificar terminologia

1. Acesse `/mcp/`
2. Verifique que a sidebar mostra "MCP Hub" (não "MCP")
3. Verifique que os badges mostram:
   - "Aplicativo local (STDIO)" em vez de "STDIO (processo local)"
   - "Servidor na nuvem (SSE)" em vez de "SSE (HTTP remoto)"
4. Verifique que a página de ativação mostra "Conector" em vez de "MCP"

## Passo 7: Verificar audit log

```powershell
& ".venv\Scripts\python.exe" -c "from mcp_hub.models import McpActivationLog; print(McpActivationLog.objects.count())"
```
Resultado esperado: `>= 1` (pela ativação do passo 3)

## Passo 8: Rodar testes

```powershell
& ".venv\Scripts\python.exe" -m pytest ferramentas/tests/ billing_byok/tests/test_providers.py interface_no_code/tests/ mcp_hub/tests/ --tb=short
```
Resultado esperado: todos verdes (125+ testes)

## Passo 9: Verificar admin

1. Acesse `http://127.0.0.1:8000/admin/mcp_hub/mcpactivationlog/`
2. Verifique que os logs de ativação aparecem com: employee, preset, metodo, created_at

## Problemas comuns

| Sintoma | Causa | Solução |
|---------|-------|---------|
| `MigrationNotFoundError` | Migration não criada | Rodar `makemigrations` novamente |
| Copilot não aparece | LLM não configurado | Verificar HARNESS_DEFAULT_PROVIDER no .env |
| help_text não aparece | Preset sem config_fields | Rodar `seed_mcp_presets` novamente |
| Link obtention_url quebrado | URL inválida no seed | Verificar config_fields do preset |
