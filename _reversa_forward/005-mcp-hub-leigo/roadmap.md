# Roadmap: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`
> Requirements: `_reversa_forward/005-mcp-hub-leigo/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Dois deltas sobre o MCP Hub existente: (1) enriquecer o seed de presets com `config_fields` obrigatório para os 26 que requerem API key, traduzir terminologia nos templates e adicionar `obtention_url` ao schema; (2) criar campo de busca com copilot LLM na view `mcp_lista` e model `McpActivationLog` para audit log. O copilot é integrado ao campo de busca existente, não uma view separada.

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| (sem `.reversa/principles.md` encontrado) | N/A | N/A |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Adicionar `obtention_url` ao schema de `config_fields` em vez de campo separado no model | Campo extra no JSON é mais flexível, não requer migração | Campo separado no McpPreset (requer migration) | 🟢 |
| D-02 | Model `McpActivationLog` separado (padrão `SkillAuditEvent`) em vez de campo JSON | Consistência com padrão existente, query indexada, admin Django | Campo JSON no McpServerConnector (não indexável) | 🟢 |
| D-03 | Copilot integrado no campo de busca `/mcp/` em vez de view separada | UX unificada, campo já existe, menos cliques | View `/mcp/copilot/` separada (mais clicks) | 🟢 |
| D-04 | Preview sempre obrigatório antes de ativar via copilot | Segurança: evitar ativação acidental por LLM | Ativar direto (risco de erro) | 🟢 |
| D-05 | Fallback sem LLM: campo busca por nome | Funcionalidade básica preservada sem depender de LLM | Ocultar campo (perde funcionalidade) | 🟢 |
| D-06 | Tradução terminológica em templates via constantes Django | Manutenção centralizada, consistência em todos os templates | Hardcoded em cada template (duplicação) | 🟡 |

## 4. Premissas

Nenhuma premissa adotada. Todas as dúvidas foram resolvidas na sessão de clarify.

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| McpPreset | `mcp_hub/models.py` | regra-alterada | Schema `config_fields` expandido com `obtention_url` |
| McpActivationLog | `mcp_hub/models.py` | componente-novo | Model de audit log (padrão SkillAuditEvent) |
| mcp_lista | `mcp_hub/views.py` | contrato-alterado | View recebe campo de busca com copilot LLM |
| mcp_ativar_preset | `mcp_hub/views.py` | regra-alterada | Template renderiza `obtention_url` como link |
| seed_mcp_presets | `mcp_hub/management/commands/seed_mcp_presets.py` | regra-alterada | 26 presets ganham `config_fields` com help_text e obtention_url |
| mcp_lista.html | `mcp_hub/templates/mcp_hub/mcp_lista.html` | contrato-alterado | Campo de busca com suporte a linguagem natural |
| mcp_ativar.html | `mcp_hub/templates/mcp_hub/mcp_ativar.html` | contrato-alterado | Renderiza `obtention_url` como link clicável |
| base.html | `interface_no_code/templates/base.html` | regra-alterada | Terminologia traduzida na sidebar |

## 6. Delta no modelo de dados

- Novo model `McpActivationLog` com campos: id (BigAutoField), employee (FK Employee nullable), preset (FK McpPreset nullable), connector_id (UUID), metodo (CharField choices: wizard/copilot), message_text (TextField nullable), created_at (DateTimeField auto_now_add)
- Índices: [preset, metodo], [created_at]
- Campo `obtention_url` adicionado ao schema de `config_fields` (JSONField existente, sem migration)
- Detalhe completo em: `_reversa_forward/005-mcp-hub-leigo/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| POST /mcp/ (busca copilot) | HTTP | `_reversa_forward/005-mcp-hub-leigo/interfaces/mcp-busca-copilot.md` |

## 8. Plano de migração

1. Criar model `McpActivationLog` em `mcp_hub/models.py`
2. Rodar `makemigrations` + `migrate`
3. Atualizar `seed_mcp_presets.py` com config_fields para 26 presets
4. Rodar `seed_mcp_presets` para atualizar presets existentes
5. Atualizar `mcp_ativar.html` para renderizar `obtention_url`
6. Atualizar `mcp_lista.html` para campo de busca com copilot
7. Atualizar `mcp_lista view` para processar mensagem via LLM
8. Traduzir terminologia em `base.html` e templates mcp_hub
9. Criar registros de audit log nas views de ativação
10. Rodar testes completos

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| LLM alucina preset incorreto | médio | médio | Preview obrigatório + validação de preset existente |
| Config_fields ficam desatualizados quando provedores mudam | baixo | alto | obtention_url aponta para doc oficial (atualizado pelo provedor) |
| Seed de 26 presets é demorado | baixo | baixo | Script idempotente (update_or_create) |
| Copilot增加了 latência na busca | baixo | baixo | LLM chamado apenas se mensagem > 10 chars e não é busca simples |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Suite de 125 testes continua verde
- [ ] McpActivationLog criado e com migration aplicada
- [ ] 26 presets com config_fields (help_text + obtention_url)
- [ ] Template mcp_ativar renderiza obtention_url como link
- [ ] Campo de busca na lista aceita linguagem natural (se LLM)
- [ ] Preview obrigatório antes de ativar via copilot
- [ ] Terminologia traduzida em todos os templates

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-22 | Versão inicial gerada por `/reversa-plan` | reversa |
