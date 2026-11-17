# Surface: Auditoria, Observabilidade & Conformidade

- **ID:** S10
- **Mode:** Read (operacional) — ênfase em compreensão, com ações de investigação/exportação/drill-down
- **Phase:** F2–F5 (drill-downs acessíveis desde cedo)
- **Status:** redesign de apresentação e navegação, preservando dados e controles

## Purpose
Permitir que perfis autorizados compreendam e investiguem o que aconteceu na Empresa: auditoria de sessões/ações, custos, métricas/observabilidade, segurança e conformidade (incl. LGPD), com clareza e rastreabilidade.

## Scope (rotas / templates / áreas)
- **Auditoria:** `/auditoria/`, `/auditoria/sessao/<id>/timeline/`, `/auditoria/sessao/<id>/grafo/`, `/auditoria/custos/`, `/auditoria/exportar/csv|json/`.
- **Observabilidade:** `/observabilidade/`, `/observabilidade/metricas/tenant/<id>/`, `/observabilidade/metricas/agente/<id>/`.
- **Painéis:** `/painel/` (custos), `/painel/seguranca/`, `/painel/executivo/`, `/orquestracao/` (legado).
- **LGPD / direitos do titular:** `/compresa/` e sub-rotas (confirmar, exportar, corrigir, eliminar, dpia).

## Key UX (alinhado a `DESIGN.md` e `03`)
- Dashboards e relatórios limpos, hierarquia tipográfica clara, filtros e drill-down (sessão, agente, período) sem sobrecarga.
- Estados vazio/sem permissão/erro explícitos; exportações acessíveis.
- Integração como destino de drill-down a partir de Operação, Chat, Colaborador e Início.

## Backend & data (`04`, `05`, `07`)
- Apps `auditoria`, `observabilidade`, views/painéis em `interface_no_code`; portal LGPD (`views/compliance.py`).
- Acesso restrito por permissão/capacidade (`pode_ver_auditoria`, checks de app) e escopo do tenant (`07`).
- Dados de auditoria/trace preservados; sem expor conteúdo sensível indevido.

## Accessibility & constraints
- Tabelas/gráficos/linhas do tempo com alternativas textuais/legíveis; navegação por teclado.
- Sem inventar métricas ou conclusões de conformidade além do suportado.

## References
- Mock (drill-downs), `02`, `03`, `04` §5,§7, `05` (observabilidade/auditoria/LGPD), `06`, `07`, `08`.
