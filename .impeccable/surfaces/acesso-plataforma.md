# Surface: Acesso & Plataforma

- **ID:** S11
- **Mode:** Operate
- **Phase:** F1/F5 (alinhamento visual e copy), com cuidado para não bloquear fluxos críticos
- **Status:** ajuste visual/linguagem; preservar segurança e fluxos

## Purpose
Cobrir entrada e gestão de plataforma com clareza e segurança: autenticação, onboarding de registro (quando aplicável), primeiro acesso e administração de Empresas/superusuários — distinguindo contexto de plataforma do contexto de uma Empresa.

## Scope (rotas / templates / áreas)
- **Autenticação:** `/login/`, `/logout/`.
- **Registro/onboarding público:** `/registro/`.
- **Super Admin (plataforma):** `/super-admin/primeiro-acesso/`, `/super-admin/` (portal), `/super-admin/tenants/*` (criar/detalhe/editar/resetar senha/excluir), `/super-admin/super-users/*`.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Login/primeiro acesso limpos, feedback de erro claro, sem ambiguidade de contexto.
- Copy “Empresa” (tenant) onde fizer sentido; portal de plataforma visualmente distinto do uso operacional da Empresa.
- Ações destrutivas/sensíveis (excluir Empresa, reset de senha) com confirmação e mensagens explícitas.

## Backend & data (`04`, `05`, `07`)
- `LoginComLimite`, `logout_view`, `super_admin/views.py`, `multi_tenant/onboarding.provisionar_tenant`.
- `/super-admin/primeiro-acesso/` liberado pelo gate em condição especial; demais rotas de plataforma restritas a `is_superuser` (`07`).
- Preservar segurança (rate limit/login, resets, isolamento entre Empresas).

## Accessibility & constraints
- Formulários acessíveis (labels, foco, erro), teclado; contraste e responsividade.
- Não alterar semântica de autenticação/autorização.

## References
- `02`, `03`, `04` §1-§2, `06` F1/F5, `07`, `08`.
