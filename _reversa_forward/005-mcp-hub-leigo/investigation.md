# Investigation: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`

## Pesquisa de fundo

### Padrão de audit log existente

O projeto já possui dois padrões de auditoria:

1. **`SkillAuditEvent`** (`skills/models.py:153`): Model dedicado com FK para Employee, action (choices), before/after snapshot, timestamps. Criado por `_log_audit()` em `skills/views.py:45`.

2. **`ToolCallLog`** (`ferramentas/models.py:88`): Log de chamadas de ferramenta com spec, resultado, duração.

Ambos usam model dedicado (não campo JSON), com índices para query eficiente.

### Padrão de busca existente

A view `mcp_lista` (`mcp_hub/views.py:30`) já possui campo de busca `q` que filtra por nome, descrição e categoria via `Q` objects. O template `mcp_lista.html:34` renderiza um input com placeholder "Buscar MCPs por nome, descricao ou categoria...".

### Schema config_fields atual

O schema de `config_fields` suporta: `name`, `label`, `type` (text/password/url), `required`, `placeholder`, `help_text`. **Não possui `obtention_url`** — esse é o gap principal.

### Form McpAtivarForm

O form dinâmico (`mcp_hub/forms.py:19`) já renderiza campos baseado em `config_fields`, incluindo `help_text`. Falta suporte a `obtention_url` como link.

## Alternativas avaliadas

### 1. Campo de busca com copilot (escolhido)

**Prós**: UX unificada, campo já existe, menos cliques, busca por nome continua funcionando sem LLM.
**Contras**: LLM pode alucinar, precisa de validação.
**Mitigação**: Preview obrigatório + validação de preset existente.

### 2. View separada `/mcp/copilot/`

**Prós**: Separação clara de responsabilidades.
**Contras**: Mais cliques, UX fragmentada, duplicação de template.
**Descartado**: UX inferior.

### 3. Modo toggle técnico/leigo

**Prós**: Flexibilidade.
**Contras**: Complexidade desnecessária, manutenção de dois modos.
**Descartado**: Over-engineering.

## Padrões aplicáveis

- **Django model pattern**: Model dedicado para audit (não JSON field)
- **Form pattern**: Dinâmico via `config_fields` (já implementado)
- **Template pattern**: Tailwind utility classes com tokens customizados
- **LLM integration pattern**: `RoteadorLLM` para rotear para provider configurado

## Fontes externas

- Gmail API Console: https://console.cloud.google.com/apis/credentials
- GitHub PAT: https://github.com/settings/tokens
- Slack API: https://api.slack.com/apps
- Asaas API: https://docs.asaas.com/

## Conclusões

1. O gap principal é `obtention_url` no schema de `config_fields` — campo novo, sem migration
2. `McpActivationLog` segue padrão existente (`SkillAuditEvent`) — model novo com migration
3. Copilot integrado no campo de busca — view existente expandida, não nova
4. Tradução terminológica é mudança de template, sem impacto no backend
