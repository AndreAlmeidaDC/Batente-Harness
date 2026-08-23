# Requirements: MCP Hub — Marketplace Plug-and-Play

> Identificador: `004-mcp-hub`
> Data: `2026-08-22`
> Dependencia: `003-motor-de-agentes` (Fase 7 — MCP Presets, Tools REST)

## Problema

Hoje, ativar um MCP preset requer understanding tecnico (transport_type, command, args). O usuario nao sabe se a conexao funcionou apos ativar. Nao ha status visual, toggle on/off, ou rotação de credenciais. A app `ferramentas/` acumula 6 responsabilidades (MCP, ToolBus, REST, DuckDB, visualizacao, supervision) e esta se tornando ingovernavel.

## Objetivos

1. **Ativacao simplificada**: usuario preenche apenas o necessario (API key, URL) — sem campos tecnicos
2. **Plug-and-play real**: teste de conexao pos-ativacao, status visual, toggle on/off
3. **Seguranca**: credenciais no Vault (padrao BYOK), nunca em claro
4. **Isolamento**: app `mcp_hub/` dedicada, separada de `ferramentas/` (runtime)
5. **Rastreabilidade**: cada connector sabe qual preset o originou

## User Stories

### US-01: Ativacao com config minima
**Como** supervisor quero ativar um MCP preset preenchendo apenas API key/URL
**Para** que eu nao precise entender de transport_type, command ou args
**Criterio**: formulario mostra so campos declarados em `config_fields`

### US-02: Teste de conexao
**Como** supervisor quero testar se o MCP funciona apos ativar
**Para** que eu saiba se posso usar o agente
**Criterio**: botao "Testar" chama `list_tools` e mostra resultado (tools encontradas ou erro)

### US-03: Status visual
**Como** supervisor quero ver o status de cada MCP na lista
**Para** saber rapidamente quais estao funcionando
**Criterio**: badge verde (conectado), vermelho (erro), cinza (nao testado)

### US-04: Toggle on/off
**Como** supervisor quero desativar um MCP sem perder configuracao
**Para** pausar uso temporariamente
**Criterio**: toggle na lista, `is_active` muda, credenciais preservadas

### US-05: Rotação de credencial
**Como** supervisor quero trocar uma API key sem reinstalar o MCP
**Para** quando a chave expira ou e comprometida
**Criterio**: botao "Atualizar key" no detalhe, chama `rotate_secret` do Vault

### US-06: Pagina de detalhe
**Como** supervisor quero ver detalhes do MCP ativo
**Para** entender quais ferramentas estao disponiveis e gerenciar configuracoes
**Criterio**: pagina mostra credenciais mascaradas, ferramentas expostas, toggle, botao atualizar

### US-07: Isolamento por departamento
**Como** supervisor quero que cada departamento tenha suas proprias credenciais MCP
**Para** que o WhatsApp do RH seja separado do WhatsApp de Vendas
**Criterio**: credenciais escopo departamento (com opcao de herdar do tenant)

## Requisitos Funcionais

### RF-01: Campo `config_fields` no McpPreset
- Campo JSON `config_fields` lista campos necessarios para ativacao
- Cada campo: `name`, `label`, `type` (password/text/url), `required`, `placeholder`, `help_text`
- Presets sem `config_fields` continuam instalando direto (fluxo atual preservado)

### RF-02: Formulario dinamico de ativacao
- View `mcp_ativar_preset` renderiza campos baseado em `config_fields`
- Campos `password` sao salvos no Vault (nunca no banco)
- Campos demais sao salvos em `user_config` do connector
- Feedback pos-ativacao: "MCP ativado! Testar conexao?"

### RF-03: Teste de conexao
- View `mcp_testar_conexao` (AJAX) chama `list_tools` do connector
- Retorna JSON: `{status: "ok"|"error", tools: [...], error: "..."}`
- Botao "Testar" no form de ativacao e no detalhe do MCP

### RF-04: Status de saude
- Campo `health_status` no `McpServerConnector`: `unknown`, `healthy`, `error`
- Campo `last_health_check` (datetime)
- Atualizado apos teste de conexao ou apos N execucoes

### RF-05: Toggle on/off
- View `mcp_toggle` alterna `is_active` sem perder config
- Badge visual na lista reflete estado

### RF-06: Rotacao de credencial
- View `mcp_rotacionar_credencial` chama `vault.rotate_secret()`
- Formulario pede nova key, atualiza `api_key_vault_ref`
- Historico de rotacoes (log)

### RF-07: Pagina de detalhe
- View `mcp_detalhe` mostra: nome, status, ferramentas, credenciais mascaradas
- Links: Testar, Toggle, Atualizar key, Editar, Desinstalar

### RF-08: Servico de credenciais
- `McpCredentialService` encapsula Vault para MCP
- Metodos: salvar, obter, rotacionar, revogar, injetar env vars
- Padrao BYOK existente (`billing_byok.services.vault`)

## Requisitos Nao-Funcionais

### RNF-01: Migracao segura
- `SeparateDatabaseAndState` para mover models entre apps
- Dados preservados (nenhum delete)
- Rollback possivel

### RNF-02: Compatibilidade retroativa
- Templates existentes continuam funcionando
- AgentTemplate.mcp_servers M2M atualizado sem quebra
- Rotas `/mcp/` mantidas ( URLs nao mudam para o usuario)

### RNF-03: Testes
- 100% das novas views com teste
- Teste de integracao: ativar preset → preencher key → testar conexao
- Teste de migracao: dados existentes preservados

### RNF-04: Performance
- Teste de conexao com timeout (10s max)
- Cache de ferramentas por connector (invalida apos toggle/desinstalacao)

## Restricoes

- **Vault**: `VaultMock` em dev (Fernet), `HashiCorp` em prod (nao implementado ainda)
- **Nao**: refactor de `ferramentas/toolbus.py` (fora de escopo)
- **Nao**: marketplace publico (so presets internos seedados)
- **Nao**: pagamento por MCP (gratuito, mas com limits por plano)

## Fora de Escopo

- Marketplace publico com uploads de terceiros
- OAuth2 flow completo (solo API key por enquanto)
- Monitoring continuo (health check sob demanda)
- Multi-tenant de credenciais (heranca tenant→departamento e opcional)

## Metricas de Sucesso

| Metrica | Target |
|---------|--------|
| Tempo para ativar MCP com API key | < 30 segundos |
| Testes passando | 100% (existentes + novos) |
| Migracao | Zero perda de dados |
| Breaking changes | Zero para URLs existentes |
