# Surface: Ajustes & Integrações

- **ID:** S9
- **Mode:** Operate
- **Phase:** F4
- **Status:** reorganização por intenção (workspace) com deep-links para gestão avançada

## Purpose
Concentrar a configuração e governança da Empresa em domínios compreensíveis: Modelos & Chaves, Conhecimento & RAG, Integrações (MCP/REST/A2A/plugins/skills/ferramentas/e-mail), Pessoas & Acessos e Política de IA — mantendo acesso a capacidades avançadas.

## Scope (rotas / templates / áreas)
- **Hub/config:** `/config/`, `/config/llm/*`, `/config/byok/` (redirect) e `/billing/byok/`, `/config/departamento/novo|<id>/editar`, `/config/rag/`.
- **Integrações:** `/tools-rest/*`, `/mcp/*` (`mcp_hub`), `/a2a/*`, `/plugins/*`, `/ferramentas/*`, `/skills/*`, `/email-config/*`.
- **Governança/pessoas:** `/governanca/*` (deptos, presets, usuários, níveis).
- **APIs de apoio:** `/api/melhorar-texto/`.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Workspace por domínio com estado/pendência/CTA e deep-links; navegação Admin & Integrações colapsável (não poluir uso diário).
- Modelos & Chaves: conexão/teste, modelo padrão, BYOK — linguagem clara, sem expor segredos.
- Integrações e skills: listar/ativar/configurar/testar conforme tipo; refletir restrições de política.
- Pessoas & Acessos: usuários, níveis/papéis e estrutura administrativa alinhados a `07`.

## Backend & data (`04`, `05`, `07`)
- `views_config.py`, `views_billing.py`, `views_tools.py`, `views_governanca.py`, `views_email_config.py`, apps `mcp_hub`, `a2a_hub`, `plugin`, `ferramentas`, `skills`.
- Permissões sensíveis: `pode_gerenciar_billing`, `pode_gerenciar_usuarios`, `pode_gerenciar_departamentos`, tenant admin/supervisor conforme caso (`07`).
- Opções e ativações filtradas/validadas contra Política de IA; enforcement fail-closed preservado.

## Accessibility & constraints
- Formulários e tabelas acessíveis; confirmação em ações destrutivas; mensagens acionáveis.
- Sem segredos em respostas/UI; CSRF em mutações.

## References
- Mock (aba Ajustes), `02`, `03`, `04` §7, `05`, `06` F4, `07`, `08`.
