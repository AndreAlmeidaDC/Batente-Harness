# Roadmap: Plugin System

> Identificador: `007-plugin-system`
> Data: `2026-08-25`
> Requirements: `_reversa_forward/007-plugin-system/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

🟡 Criar nova app Django `plugin/` seguindo o padrão das apps existentes (mcp_hub, skills). A app terá:
- **Models**: Plugin, PluginManifest, PluginComponent, PluginAuditLog
- **Services**: PluginRegistry (descoberta e lifecycle), ClaudeCodeAdapter (parser manifest.json)
- **Views**: CRUD básico + ativação por tenant
- **Integration**: Ponto de entrada para plugins Claude Code, com hooks de auditoria para conformidade

A abordagem é incremental: primeiro plugins simples (skills apenas), depois hooks e MCP servers.

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Multi-tenancy | Plugin ativo por tenant, herança departamento/agente | respeita |
| Conformidade LGPD | Hooks de auditoria obrigatórios para ações de plugins | respeita |
| Separação de responsabilidades | Plugin system é separado de skills/MCP/tools/A2A | respeita |
| Backward compatibility | Sistemas existentes permanecem inalterados | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Nova app Django `plugin/` (não modificar apps existentes) | Manter separação e evitar breaking changes | Modificar skills/ ou ferramentas/ | 🟢 |
| D-02 | Models seguem padrão Django com FK para Tenant | Consistência com multi_tenant, billing_byok | Usar models abstratos ou mixins | 🟢 |
| D-03 | ClaudeCodeAdapter como service isolado | Fácil de testar e substituir por DeepSeekAdapter depois | Integrar parsing diretamente nos views | 🟡 |
| D-04 | Skills de plugins usam prefixo `plugin-name:` | Evitar conflito com skills nativas do harness | Usar namespace separado | 🟡 |
| D-05 | Auditoria via signal Django (post_save, post_delete) | Não acoplado à lógica de negócio | Interceptação manual em cada view | 🟡 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| Manifest.json do Claude Code tem formato estável | RF-02 | Plugins quebram a cada atualização do Claude Code |
| Plugins simples (skills apenas) são o caso de uso principal | Escopo mínimo | Usuários querem hooks/MCP desde o início |
| Hierarquia tenant → depto → agente funciona para plugins | RN-03 | Plugins não respeitam isolamento de tenants |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| Plugin System | N/A (novo) | componente-novo | Nova app `plugin/` com models, services, views |
| Skill Integration | `_reversa_sdd/sdd/skills.md` | contrato-novo | Plugins podem registrar skills no catálogo |
| Audit Integration | `_reversa_sdd/sdd/auditoria.md` | contrato-novo | Ações de plugins geram entradas de auditoria |
| Tenant Integration | `_reversa_sdd/sdd/multi-tenant-auth.md` | contrato-novo | Plugins são ativados por tenant |

## 6. Delta no modelo de dados

- Resumo das mudanças: Nova tabela `plugin_plugin` com campos id, name, version, description, author, manifest_json, status, harness_min_version, created_at, updated_at. Tabela `plugin_component` com plugin_id, component_type (skill/hook/mcp), component_name, component_config. Tabela `plugin_audit_log` com plugin_id, tenant_id, action, details, timestamp.
- Detalhe completo em: `_reversa_forward/007-plugin-system/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Plugin Install API | HTTP REST | `_reversa_forward/007-plugin-system/interfaces/plugin-install.md` |
| Plugin Activate API | HTTP REST | `_reversa_forward/007-plugin-system/interfaces/plugin-activate.md` |
| Claude Code Manifest | Arquivo | `_reversa_forward/007-plugin-system/interfaces/claude-manifest.md` |

## 8. Plano de migração

1. Criar app `plugin/` com `python manage.py startapp plugin`
2. Criar models (Plugin, PluginComponent, PluginAuditLog)
3. Criar migration e aplicar
4. Criar ClaudeCodeAdapter service
5. Criar PluginRegistry service
6. Criar views (list, detail, install, activate, deactivate)
7. Criar URLs e templates
8. Criar admin interface
9. Criar testes unitários e de integração
10. Documentar uso

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Manifest.json do Claude Code muda | médio | médio | Testes de compatibilidade semanais |
| Performance com muitos plugins | médio | baixo | Cache de manifest parseado |
| Conflito de nomes de skills | baixo | médio | Prefixo obrigatório `plugin-name:` |
| Plugins de terceiros violem segurança | alto | baixo | Sandbox + hooks de auditoria |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] Testes passando com cobertura ≥ 80%
- [ ] Migração aplicada sem erros
- [ ] Plugin simples do Claude Code instalado e ativado com sucesso
- [ ] Auditoria registrando todas as ações

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-25 | Versão inicial gerada por `/reversa-plan` | reversa |