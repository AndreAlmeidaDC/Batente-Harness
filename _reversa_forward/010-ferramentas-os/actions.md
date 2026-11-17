# Actions: ferramentas_os — Tools de Manipulação de Arquivos do SO

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`
> Roadmap: `_reversa_forward/010-ferramentas-os/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 23 |
| Paralelizáveis (`[//]`) | 7 |
| Maior cadeia de dependência | 12 |

## Fase 1, Preparação

<!-- Setup, scaffolding, migrações iniciais, configuração de infraestrutura local. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar models RaizAutorizada, PacoteMudancas, OperacaoArquivo, FileOperationLog | - | - | `ferramentas/models.py` | 🟢 | `[X]` |
| T002 | Criar migration 0011 para os 4 modelos novos | T001 | - | `ferramentas/migrations/0011_ferramentas_os_modelos.py` | 🟢 | `[X]` |
| T003 | Criar estrutura do app ferramentas/ (services/, views/, urls.py) | - | `[//]` | `ferramentas/services/` | 🟢 | `[X]` |
| T004 | Configurar settings relacionados (rate limit Redis, quarentena, backup) | - | `[//]` | `harness_base_pme/settings/base.py` | 🟡 | `[X]` |

## Fase 2, Testes

<!-- Testes que precisam existir antes ou logo após o núcleo. Omitir se a equipe não pratica TDD. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T005 | Teste unitário de resolver_caminho contra RaizAutorizada (caminho válido) | T001 | `[//]` | `ferramentas/tests/test_resolver_caminho.py` | 🟡 | `[X]` |
| T006 | Teste de path traversal e symlink escape bloqueados | T001 | `[//]` | `ferramentas/tests/test_resolver_caminho.py` | 🟡 | `[X]` |
| T007 | Teste de isolamento multi-tenant (tenant A não vê raiz do tenant B) | T001 | `[//]` | `ferramentas/tests/test_resolver_caminho.py` | 🟡 | `[X]` |

## Fase 3, Núcleo

<!-- Lógica central da feature. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T008 | Implementar resolver_caminho blindado (versão do design.md) | T001, T002 | - | `ferramentas/caminhos.py` | 🟡 | `[X]` |
| T009 | Implementar decorator @com_caminhos estendido (modo leitura/escrita) | T008 | - | `ferramentas/caminhos.py` | 🟡 | `[X]` |
| T010 | Implementar 5 tools de leitura (listar_diretorio, info_arquivo, ler_texto, calcular_hash, encontrar_duplicatas) | T009 | - | `ferramentas/services/tools_leitura.py` | 🟡 | `[X]` |
| T011 | Implementar 6 tools de escrita com requer_aprovacao=True | T010 | - | `ferramentas/services/tools_escrita.py` | 🟡 | `[X]` |
| T012 | Implementar 3 tools de exclusão com quarentena (_quarentena/) | T011 | - | `ferramentas/services/tools_exclusao.py` | 🟡 | `[X]` |
| T013 | Implementar 2 tools de organização (organizar_por_extensao, limpar_temporarios) | T012 | - | `ferramentas/services/tools_organizacao.py` | 🟡 | `[X]` |

## Fase 4, Integração

<!-- Cola com outras partes do sistema, contratos externos, ganchos. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T014 | Integrar SecurityEvent para bloqueios de rate limit e traversal | T013 | - | `ferramentas/services/rate_limit.py`, `ferramentas/services/tools_leitura.py`, `ferramentas/services/tools_escrita.py`, `ferramentas/services/tools_exclusao.py`, `ferramentas/services/tools_organizacao.py` | 🟡 | `[X]` |
| T015 | Integrar limpar_retidos() para limpeza de quarentena após 30 dias | T013 | - | `observabilidade/compliance.py` | 🟡 | `[X]` |
| T016 | UI de raízes autorizadas (CRUD por tenant/department) | T013 | - | `ferramentas/views.py`, `ferramentas/urls.py`, `ferramentas/templates/ferramentas/raizes_lista.html`, `ferramentas/templates/ferramentas/raiz_form.html`, `ferramentas/templates/ferramentas/raiz_confirmar_exclusao.html` | 🟡 | `[X]` |
| T017 | Card de aprovação inline + modal destrutivo (HTMX) | T016 | - | `ferramentas/templates/ferramentas/card_aprovacao_arquivo.html`, `ferramentas/templates/ferramentas/modal_acao_destrutiva.html` | 🟡 | `[X]` |
| T018 | Polícia de IA fail-closed integrado a politica_guardrails.py | T016 | - | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | `[X]` |

## Fase 5, Polimento

<!-- Logs, telemetria, mensagens de erro, documentação curta. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T019 | Implementar rate limit via Redis (60 op/min por sessão) | T018 | - | `ferramentas/services/rate_limit.py` | 🟡 | `[X]` |
| T020 | Implementar lock exclusivo por caminho (anti-TOCTOU, fcntl.flock) | T019 | - | `ferramentas/services/file_lock.py` | 🟡 | `[X]` |
| T021 | Implementar backup automático em _quarentena/_backup/ (7 dias) | T020 | - | `ferramentas/services/tools_escrita.py` (funcao _backup_arquivo) | 🟡 | `[X]` |
| T022 | Testes de TOCTOU e concorrência (hash_antes, lock) | T020 | - | `ferramentas/tests/test_toctou.py` | 🟡 | `[X]` |
| T023 | Documentação curta e logs de auditoria | T022 | `[//]` | `ferramentas/README.md` | 🟢 | `[X]` |

## Notas de execução

<!--
Reservado para /reversa-coding registrar avisos ou observações que surgiram durante a execução.
Não use isso para corrigir ações, edits manuais ficam fora desse arquivo, vão direto no código.
-->

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-to-do` | reversa |
