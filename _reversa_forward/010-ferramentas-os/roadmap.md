# Roadmap: ferramentas_os — Tools de Manipulação de Arquivos do SO

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`
> Requirements: `_reversa_forward/010-ferramentas-os/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Implementar a categoria `os_arquivo` com 16 tools unitárias (5 leitura, 6 escrita, 3 exclusão, 2 organização) dentro do app `ferramentas/` existente, ancorada no SDD blindado de `_reversa_sdd/ferramentas_os/`. A abordagem segue o princípio D003 ("Código impõe, Prompt sugere"): o LLM propõe a operação, mas a segurança (sandbox, allowlist, gate humano, quarentena) vive no código. O fluxo é sandbox-first/apply-after: simulação → auditoria → aprovação humana → aplicação atômica com lock e anti-TOCTOU. Nenhuma tool executa código/shell. O rate limit usa Redis (já disponível no Compose). A UI de aprovação usa HTMX seguindo o padrão do `chat_agente.html`. Não há companion app na v1 — mutações aplicam-se diretamente no Django através da sandbox existente (`permissoes/sandbox.py`).

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| D003: "Código impõe, Prompt sugere" | Allowlist, gates, aprovação e quarentena vivem em código, não no prompt | respeita |
| A003: `ferramentas` = núcleo compartilhado | Tools `os_arquivo` adicionam-se ao ToolBus existente sem novo app | respeita |
| R001: Isolamento por tenant | `RaizAutorizada` por tenant/department, `tenant_id` desnormalizado em logs | respeita |
| R006: Ações mutáveis exigem aprovação | Escrita/exclusão/outras mutações passam por `PacoteMudancas` com gate humano | respeita |
| R021: `ToolBus.permitidas()` em código | Allowlist granular por tool, aplicada antes de qualquer operação FS | respeita |
| D001: Alta coesão | Cada tool faz uma única ação unitária | respeita |
| D002: Baixo acoplamento | `resolver_caminho` é injetável; ToolBus é o único ponto de registro | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Rate limit via Redis (já no Compose) | Compartilhado entre workers, janela deslizante com TTL, menor latência que PostgreSQL para dado volátil | Memória local (não global em multi-processo), PostgreSQL (consumo de conexão DB) | 🟢 |
| D-02 | UI de aprovação via HTMX | Segue padrão existente do `chat_agente.html` (polling AJAX) | JavaScript puro (menos consistente com o legado), Alpine.js (nova dependência) | 🟡 |
| D-03 | Sem companion app na v1 | Mutações aplicam no Django via sandbox existente (`permissoes/sandbox.py`) | App separado (aumenta superfície de ataque, rede entre serviços, complexidade de deploy) | 🟡 |
| D-04 | `tenant_id` direto em `FileOperationLog` | Auditoria rápida por tenant sem JOIN obrigatório | Apenas FK indireta via `PacoteMudancas` (consulta mais lenta e propensa a erro) | 🟡 |
| D-05 | Lock exclusivo por caminho (fcntl.flock) | Previne TOCTOU e operações concorrentes no mesmo arquivo | Lock por sessão (serializaria operações independentes, prejudicaria throughput) | 🟡 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| Redis disponível para rate limit em todos os tenants | Seção 9 (Esclarecimentos, Q1) | Se não houver Redis, rate limit degradaria para memória local (não global) |
| HTMX disponível no padrão do chat | Seção 9 (Esclarecimentos, Q2) | Se não houver HTMX, UI exigiria JS puro ou nova dependência |
| Companion app não necessário na v1 | Seção 9 (Esclarecimentos, Q3) | Se necessário futuramente, refatoração para app separado em Fase 2 |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| `ferramentas/toolbus.py` | `_reversa_sdd/architecture.md#C4 Componentes — agente_runtime` | contrato-alterado | Adicionar categoria `os_arquivo` ao registry/allowlist |
| `ferramentas/caminhos.py` | `_reversa_sdd/ferramentas_os/design.md#resolver_caminho` | componente-extendido | Estender `resolver_caminho` com validação contra `RaizAutorizada` |
| `ferramentas/` (app) | `_reversa_sdd/inventory.md#Módulos` | componente-novo | Adicionar models, views, services para tools `os_arquivo` |
| `permissoes/` | `_reversa_sdd/domain.md#ToolBus e Allowlist` | contrato-alterado | Integrar `SecurityEvent` para bloqueios de rate limit e traversal |
| `observabilidade/compliance.py` | `_reversa_sdd/domain.md#LGPD + PL 2338 Compliance` | componente-extendido | Estender `limpar_retidos()` para limpeza de quarentena após 30 dias |

## 6. Delta no modelo de dados

- Resumo das mudanças: 4 novos modelos Django (`RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog`) com migrations, isolamento por tenant e índice composto para auditoria.
- Detalhe completo em: `_reversa_forward/010-ferramentas-os/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Nenhum | n/a | n/a |

Nenhum contrato externo (HTTP, fila, gRPC, GraphQL, arquivo) é afetado — todas as operações são internas ao Django.

## 8. Plano de migração

1. Criar migrations para `RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog`
2. Executar `makemigrations --check --dry-run` para validar limpeza
3. Aplicar migrations no banco de desenvolvimento e produção
4. Nenhuma migration de dados necessária (tabelas novas, sem dados existentes)

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Path traversal via caminhos relativos | alto | médio | `resolver_caminho` com `.resolve()` + `is_relative_to(raiz)` + bloqueio de raiz como symlink |
| TOCTOU entre aprovação e aplicação | alto | baixo | Lock exclusivo por caminho + recálculo atômico de `hash_antes` |
| Loop destrutivo de operações | alto | médio | Rate limit 60 op/min via Redis + quarentena + gate humano |
| Exfiltração de dados fora da raiz | alto | baixo | `RaizAutorizada` por tenant + `is_relative_to` em todas operações |
| Vazamento entre tenants | alto | baixo | `tenant_id` em `FileOperationLog` + filtros de escopo em todas queries |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-plan` | reversa |
