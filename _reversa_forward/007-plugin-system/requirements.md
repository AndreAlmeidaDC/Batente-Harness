# Requirements: Plugin System

> Identificador: `007-plugin-system`
> Data: `2026-08-25`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

🟡 O Plugin System é uma nova app Django que permite instalar, ativar e gerenciar plugins de ecossistemas externos (Claude Code, DeepSeek) no Harness Base PME. A primeira entrega foca em plugins simples do Claude Code (manifest.json + skills), mantendo os sistemas existentes (skills, MCP, tools, A2A) separados e independentes para usuários que preferem algo mais simples.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/sdd/tools-mcp.md#Resumo` | Barramento de ferramentas e MCP — mostra que o harness já tem ToolBus e MCP Presets | 🟢 |
| `_reversa_sdd/sdd/agent-runtime.md#Resumo` | Motor de agente — mostra LangGraph, Celery, BYOK | 🟢 |
| `_reversa_sdd/sdd/multi-tenant-auth.md` | Autenticação multi-tenant — FK Tenant em todos os models | 🟢 |
| `skills/models.py` | Skill, AgentSkill, SkillVersion — sistema atual de skills | 🟢 |
| `ferramentas/toolbus.py` | ToolBus — registro de ferramentas via decorator | 🟢 |
| `mcp_hub/models.py` | McpPreset, McpServerConnector — presets MCP database-driven | 🟢 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Super Admin | Instalar plugins do Claude Code para todos os tenants | Instala um plugin de code review que disponibiliza skills para todos os tenants |
| Supervisor | Ativar plugins específicos para seu departamento | Ativa um plugin de compliance apenas para o departamento jurídico |
| Desenvolvedor | Criar plugins internos em formato compatível | Desenvolve um plugin customizado e distribui para múltiplos tenants |
| Usuário final | Usar skills de plugins ativados | Invoca uma skill `/plugin-name:skill-name` normalmente |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** Plugins são instalados por Super Admin e ativados por tenant/departamento 🟡
   - Tipo: nova
2. **RN-02:** Cada plugin possui um manifest.json que define nome, versão, componentes (skills, hooks, mcp_servers) 🟡
   - Tipo: nova
3. **RN-03:** Plugins ativados herdam a hierarquia tenant → departamento → agente do sistema de skills 🟡
   - Origem no legado: `skills/business.py` (hierarquia de resolução)
   - Tipo: nova
4. **RN-04:** Hooks de auditoria são obrigatórios para todas as ações de plugins de terceiros 🟡
   - Tipo: nova
5. **RN-05:** Plugins não podem modificar os sistemas existentes (skills, MCP, tools, A2A) diretamente 🟡
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | O sistema deve permitir instalar plugins a partir de um diretório local contendo manifest.json | Must | Plugin instalado com status INSTALLED | 🟡 |
| RF-02 | O sistema deve parsear manifest.json no formato Claude Code (name, version, description, author, skills) | Must | Campos mapeados corretamente para o model Plugin | 🟡 |
| RF-03 | O sistema deve extrair skills/ do plugin e criar Skill models associados | Must | Skills do plugin aparecem no catálogo com prefixo `plugin-name:` | 🟡 |
| RF-04 | O sistema deve permitir ativar/desativar plugins por tenant | Must | Plugin ativo aparece nas skills do tenant | 🟡 |
| RF-05 | O sistema deve registrar todas as ações de plugins em log de auditoria | Must | AuditLog contém entradas para install, activate, skill_invoke | 🟡 |
| RF-06 | O sistema deve validar a versão mínima do harness contra o manifest | Must | Plugin com versão incompatível é rejeitado na instalação | 🟡 |
| RF-07 | O sistema deve permitir listar plugins instalados e seu status | Must | ListView mostra plugins com status, versão, componentes | 🟡 |
| RF-08 | O sistema deve suportar hooks do manifest.json (PostToolUse, PreToolUse) | Should | Hooks são executados quando os eventos correspondentes ocorrem | 🟡 |
| RF-09 | O sistema deve suportar MCP servers do manifest.json (.mcp.json) | Should | MCP servers do plugin são iniciados quando o plugin está ativo | 🟡 |
| RF-10 | O sistema deve permitir desinstalar plugins removendo seus componentes | Must | Plugin desinstalado remove skills, hooks e MCP servers associados | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Plugins não devem adicionar mais de 100ms ao tempo de resposta por skill | Impacto na experiência do usuário | 🟡 |
| Segurança | Plugins de terceiros rodam em isolamento (não acessam dados de outros tenants) | Conformidade LGPD/PL 2338 | 🟡 |
| Observabilidade | Todas as ações de plugins devem ser rastreáveis via OpenTelemetry | Padrão do harness | 🟡 |
| Compatibilidade | Manifest.json do Claude Code deve ser parseado sem modificações | Interoperabilidade | 🟡 |
| Manutenibilidade | Plugins devem ser atualizáveis sem reiniciar o servidor | Disponibilidade | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Instalar plugin Claude Code válido
  Dado um diretório com manifest.json válido do Claude Code
  Quando o Super Admin instala o plugin via admin
  Then o plugin fica com status INSTALLED e skills são extraídas

Cenário: Ativar plugin para tenant
  Dado um plugin instalado com status INSTALLED
  Quando o Supervisor ativa o plugin para seu tenant
  Then as skills do plugin ficam disponíveis para os agentes do tenant

Cenário: Plugin com versão incompatível
  Dado um manifest.json com harness_min_version superior à versão atual
  Quando tenta instalar o plugin
  Then o sistema rejeita com erro de versão incompatível

Cenário: Auditar instalação de plugin
  Dado um plugin sendo instalado
  Quando a instalação é concluída
  Then uma entrada é criada no AuditLog com ação PLUGIN_INSTALLED

Cenário: Hook de plugin é executado
  Dado um plugin ativo com hook PostToolUse
  Quando uma tool é executada com sucesso
  Then o hook do plugin é chamado com os dados da execução
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01: Instalar plugin | Must | Funcionalidade core do sistema |
| RF-02: Parsear manifest | Must | Pré-requisito para todos os outros |
| RF-03: Extrair skills | Must | Entrega valor imediato ao usuário |
| RF-04: Ativar por tenant | Must | Essencial para multi-tenancy |
| RF-05: Auditoria | Must | Conformidade LGPD/PL 2338 |
| RF-08: Hooks | Should | Funcionalidade avançada, pode vir depois |
| RF-09: MCP servers | Should | Funcionalidade avançada, pode vir depois |
| RNF de desempenho | Should | Importante mas não bloqueante no MVP |

## 9. Esclarecimentos

> Nenhuma sessão de dúvidas registrada ainda. Rode `/reversa-clarify` quando houver `[DÚVIDA]` pendente.

## 10. Lacunas

- 🔴 [DÚVIDA] Qual o formato exato do manifest.json do Claude Code que precisamos parsear? (precisamos de uma spec ou exemplos reais)
- 🔴 [DÚVIDA] Como o plugin system se integra com o sistema de permissões existente (harness_permissions)? Plugins de terceiros precisam de sandbox?
- 🔴 [DÚVIDA] Qual a expectativa de quantos plugins simultâneos por tenant? (impacta performance e isolamento)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-25 | Versão inicial gerada por `/reversa-requirements` | reversa |