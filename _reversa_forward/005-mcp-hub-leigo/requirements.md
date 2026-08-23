# Requirements: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

Melhorar o MCP Hub de 3/10 para 8/10 de facilidade para gestores de PME, mantendo 10/10 no backend. A feature entrega dois caminhos: (1) wizard de ativação com config_fields obrigatório e terminologia acessível, e (2) copilot LLM que ativa conectores via mensagem natural quando o harness tem LLM configurado. Presets do seed ganham help_text passo-a-passo e links para obtenção de chave.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/addenda/004-mcp-hub.md#Decisoes Chave` | config_fields JSON no McpPreset para form dinâmico | 🟢 |
| `_reversa_sdd/brainstorms/002-mcp-hub-leigo/framing.md#Dor` | Instalação silenciosa de presets quebrados + jergão técnico | 🟢 |
| `_reversa_sdd/brainstorms/002-mcp-hub-leigo/decision.md#Rec` | Opção A (Wizard) + Copilot LLM, 15/20 pontos | 🟢 |
| `mcp_hub/management/commands/seed_mcp_presets.py` | 38 presets seedados, NENHUM com config_fields | 🟢 |
| `mcp_hub/views.py:mcp_instalar_preset` | Cria connector sem pedir API key quando config_fields vazio | 🟢 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Gestor de PME | Conectar ferramenta externa ao agente sem programar | Abre MCP Hub, clica no preset Gmail, vê "onde obter a chave" com link, cola a chave, testa e ativa em <5 min |
| Gestor de PME (com LLM) | Ativar conector conversando | Digita "quero conectar meu Gmail" no campo de busca da lista, copilot identifica preset, mostra preview, pede só a chave |
| Técnico do time | Debugar conector | Vê terminologia técnica "(MCP)" em parenteses para orientação |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** Todo preset que requer API key DEVE ter config_fields com help_text e obtention_url definidos no seed. 🟢
   - Origem: `_reversa_sdd/brainstorms/002-mcp-hub-leigo/pre-spec.md#Escopo minimo`
   - Tipo: nova
2. **RN-02:** Terminologia visível usa linguagem simples; nome técnico aparece em parenteses: "Conector (MCP)", "Aplicativo local (STDIO)", "Servidor na nuvem (SSE)". 🟢
   - Origem: decisão do usuário em `decision.md#Decisao do usuario`
   - Tipo: nova
3. **RN-03:** Se LLM configurado (HARNESS_DEFAULT_PROVIDER + HARNESS_DEFAULT_MODEL), copilot ativa MCP via mensagem natural no campo de busca da lista; sem LLM, campo aceita apenas busca por nome. 🟢
   - Origem: decisão do usuário (esclarecimento Q1)
   - Tipo: nova
4. **RN-04:** Cada ativacao (wizard ou copilot) gera registro no model `McpActivationLog` seguindo o padrão `SkillAuditEvent`, com campos: usuario, preset, metodo (wizard/copilot), timestamp. 🟢
   - Origem: decisão do usuário (esclarecimento Q2) + padrão existente em `skills/models.py:SkillAuditEvent`
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Seed de presets com config_fields obrigatório | Must | 26 presets que requerem API key têm config_fields com name, label, type, required, help_text, obtention_url | 🟢 |
| RF-02 | Template mcp_ativar renderiza help_text e obtention_url | Must | help_text exibido abaixo do campo; obtention_url exibido como link clicável "Como obter esta chave" | 🟢 |
| RF-03 | Terminologia traduzida nos templates | Must | Todos os templates mcp_hub usam "Conector (MCP)", "Aplicativo local (STDIO)", "Servidor na nuvem (SSE)" | 🟢 |
| RF-04 | Campo de busca com copilot na lista | Should | Campo de busca no topo de /mcp/ aceita linguagem natural; se LLM configurado, identifica preset e mostra preview; sem LLM, busca por nome | 🟢 |
| RF-05 | Copilot sempre mostra preview antes de ativar | Must | Preview mostra: preset identificado, campos preenchidos, o que falta preencher; usuário confirma antes de ativar | 🟢 |
| RF-06 | Audit log via McpActivationLog | Must | Model McpActivationLog com: usuario (FK Employee), preset (FK McpPreset), metodo (choices: wizard/copilot), timestamp; padrão SkillAuditEvent | 🟢 |
| RF-07 | Fallback sem LLM | Must | Se HARNESS_DEFAULT_PROVIDER não configurado, campo de busca aceita apenas busca por nome, sem identificação via LLM | 🟢 |
| RF-08 | Validação de presenca no copilot | Must | Se LLM retornar preset inexistente ou campos faltantes, mostrar erro claro e sugerir busca manual | 🟢 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Latência do copilot < 3s para identificar preset | UX: usuário espera resposta conversacional | 🟡 |
| Seguranca | API keys continuam salvas via VaultMock (pattern BYOK) | `_reversa_sdd/addenda/004-mcp-hub.md#Decisoes Chave` | 🟢 |
| Observabilidade | McpActivationLog consultável via Django admin | Rastreabilidade de ativações, padrão SkillAuditEventAdmin | 🟡 |
| Compatibilidade | Suite de 125 testes existente continua verde | Restrição do pre-spec | 🟢 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Ativar Gmail via wizard com help_text
  Dado que o usuário está autenticado como gestor
  Quando acessa /mcp/3/ativar/
  Então vê o campo "Chave da API" com help_text "Acesse Gmail API Console para gerar sua chave"
  E vê link clicável "Como obter esta chave" apontando para obtention_url
  E consegue ativar em menos de 5 minutos

Cenário: Copilot identifica preset Gmail via campo de busca
  Dado que o harness tem LLM configurado
  Quando o usuário digita "quero conectar meu Gmail" no campo de busca da lista
  Então o copilot identifica o preset "Gmail"
  E mostra preview com: preset, campos preenchidos, o que falta preencher
  E usuário confirma antes de ativar

Cenário: Busca por nome sem LLM
  Dado que o harness NÃO tem LLM configurado
  Quando o usuário digita "gmail" no campo de busca
  Então o campo busca por nome e retorna "Gmail" como resultado

Cenário: Preset sem config_fields gera instalação direta
  Dado que o preset "Google Sheets" não requer API key
  Quando o usuário clica "Instalar"
  Então o preset é ativado silenciosamente sem formulário
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 Seed config_fields | Must | Sem isso, instalação continua quebrada silenciosamente |
| RF-02 Template help_text | Must | Interface amigável depende disso |
| RF-03 Terminologia | Must | Usuário leigo não entende MCP/STDIO/SSE |
| RF-04 Campo de busca com copilot | Should | Diferencial de UX mas wizard manual já resolve |
| RF-05 Preview antes de ativar | Must | Segurança: evitar ativação acidental |
| RF-06 McpActivationLog | Must | Rastreabilidade obrigatória |
| RF-07 Fallback sem LLM | Must | Não pode quebrar para quem não tem LLM |
| RF-08 Validação copilot | Must | Prevenir ativação incorreta |

## 9. Esclarecimentos

### Sessão 2026-08-22

- **Q:** Onde fica o campo de mensagem natural do copilot?
  **R:** Integrado na lista `/mcp/` — campo de busca no topo que aceita linguagem natural (se LLM) ou busca por nome (sem LLM). Opção C.

- **Q:** Como registrar o audit log de ativações?
  **R:** Model novo `McpActivationLog` seguindo o padrão `SkillAuditEvent` existente em `skills/models.py`. Campos: usuario (FK Employee), preset (FK McpPreset), metodo (wizard/copilot), timestamp.

- **Q:** O copilot mostra preview antes de ativar?
  **R:** Sim, sempre. Preview mostra preset identificado + campos preenchidos + o que falta preencher. Usuário confirma antes de ativar. Opção A.

## 10. Lacunas

Nenhuma dúvida restante.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-22 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-08-22 | Dúvidas resolvidas por Eli: campo copilot na lista, audit log como model, preview obrigatório | reversa |
