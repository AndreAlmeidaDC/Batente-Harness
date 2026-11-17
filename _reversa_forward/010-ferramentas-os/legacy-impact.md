# Legacy Impact — ferramentas_os (010-ferramentas-os)

> Data: `2026-11-17`
> Feature: `010-ferramentas-os` — Tools de Manipulação de Arquivos do SO
> Política de edição do legado: `allowLegacyEdits: true`, `allowedPaths: []` (liberação irrestrita)

## Resumo

Esta feature adiciona a categoria `os_arquivo` com 16 tools unitárias ao app `ferramentas/` existente, sem alterar nenhuma regra de negócio existente do legado. Todo arquivo do projeto tocado é novo ou extensão de componentes existentes, sem remoção de regras 🟢.

## Arquivos Afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `ferramentas/models.py` | `ferramentas` (modelos) | `componente-extendido` | MEDIUM | 4 modelos novos (`RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog`) |
| `ferramentas/migrations/0011_ferramentas_os_modelos.py` | `ferramentas` (migrations) | `delta-de-dados` | MEDIUM | Migration inicial para os 4 modelos novos |
| `ferramentas/services/__init__.py` | `ferramentas` (serviços) | `componente-novo` | LOW | Pacote de serviços do app |
| `ferramentas/services/tools_leitura.py` | `ferramentas` (tools) | `componente-novo` | MEDIUM | 5 tools de leitura (`listar_diretorio`, `info_arquivo`, `ler_texto`, `calcular_hash`, `encontrar_duplicatas`) |
| `ferramentas/services/tools_escrita.py` | `ferramentas` (tools) | `componente-novo` | MEDIUM | 6 tools de escrita com requer_aprovacao + backup automático |
| `ferramentas/services/tools_exclusao.py` | `ferramentas` (tools) | `componente-novo` | MEDIUM | 3 tools de exclusão com quarentena |
| `ferramentas/services/tools_organizacao.py` | `ferramentas` (tools) | `componente-novo` | MEDIUM | 2 tools de organização |
| `ferramentas/services/rate_limit.py` | `ferramentas` (segurança) | `componente-novo` | MEDIUM | Rate limit por sessão via Redis |
| `ferramentas/services/file_lock.py` | `ferramentas` (segurança) | `componente-novo` | MEDIUM | Lock exclusivo por caminho (anti-TOCTOU) |
| `ferramentas/caminhos.py` | `ferramentas` (caminhos) | `componente-extendido` | MEDIUM | `resolver_caminho` blindado contra `RaizAutorizada`; `@com_caminhos` estendido |
| `ferramentas/views.py` | `ferramentas` (UI) | `componente-extendido` | MEDIUM | Views de CRUD de raízes autorizadas |
| `ferramentas/urls.py` | `ferramentas` (UI) | `componente-extendido` | LOW | URLs de raízes autorizadas |
| `ferramentas/templates/ferramentas/raizes_lista.html` | `ferramentas` (UI) | `componente-novo` | LOW | Template de listagem de raízes |
| `ferramentas/templates/ferramentas/raiz_form.html` | `ferramentas` (UI) | `componente-novo` | LOW | Template de formulário de raiz |
| `ferramentas/templates/ferramentas/raiz_confirmar_exclusao.html` | `ferramentas` (UI) | `componente-novo` | LOW | Template de confirmação de exclusão |
| `ferramentas/templates/ferramentas/card_aprovacao_arquivo.html` | `ferramentas` (UI) | `componente-novo` | LOW | Card de aprovação inline HTMX |
| `ferramentas/templates/ferramentas/modal_acao_destrutiva.html` | `ferramentas` (UI) | `componente-novo` | LOW | Modal de ação destrutiva HTMX |
| `ferramentas/README.md` | `ferramentas` (docs) | `componente-novo` | LOW | Documentação curta da categoria `os_arquivo` |
| `ferramentas/tests/test_resolver_caminho.py` | `ferramentas` (testes) | `componente-novo` | MEDIUM | Testes de caminho (traversal, symlink, isolamento) |
| `ferramentas/tests/test_toctou.py` | `ferramentas` (testes) | `componente-novo` | MEDIUM | Testes de TOCTOU e lock |
| `harness_base_pme/settings/base.py` | `harness_base_pme` (config) | `componente-extendido` | LOW | Configurações de rate limit, quarentena, backup |
| `agente_runtime/grafo/politica_guardrails.py` | `agente_runtime` (guardrails) | `componente-extendido` | MEDIUM | `verificar_tool_os_arquivo` + extensão de `aplicar_guardrails_tool` |
| `observabilidade/compliance.py` | `observabilidade` (compliance) | `componente-extendido` | MEDIUM | `limpar_quarentena_arquivos` para limpeza após 30 dias |

## Diff Conceitual por Componente

### `ferramentas/models.py`
- **Adição**: 4 modelos Django para suporte à categoria `os_arquivo` (`RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog`).
- **Nenhum modelo existente foi alterado.**

### `ferramentas/caminhos.py`
- **Extensão**: `resolver_caminho()` agora valida contra `RaizAutorizada` do banco (quando existir para o tenant), bloqueia escrita em raízes modo "leitura" e verifica `tamanho_max_arquivo_mb`.
- **Extensão**: `@com_caminhos` aceita parâmetros `escrita` e `verificar_tamanho_max`.

### `ferramentas/services/`
- **Novos módulos**: `tools_leitura.py`, `tools_escrita.py`, `tools_exclusao.py`, `tools_organizacao.py`, `rate_limit.py`, `file_lock.py`.
- Todas as 16 tools implementam sandbox-first (resolução via `resolver_caminho` antes de qualquer operação no FS).
- Tools de escrita/exclusão/outras mutações geram `PacoteMudancas` + `OperacaoArquivo` + `FileOperationLog` dentro de `transaction.atomic()`.

### `harness_base_pme/settings/base.py`
- **Extensão**: Novas settings `FERRAMENTAS_OS_RATE_LIMIT_*`, `FERRAMENTAS_OS_QUARANTENIA_DIR`, `FERRAMENTAS_OS_BACKUP_RETENCAO_DIAS`, `FERRAMENTAS_OS_LOCK_DIR`.

### `agente_runtime/grafo/politica_guardrails.py`
- **Extensão**: Nova função `verificar_tool_os_arquivo()` com categoria `sistema_arquivos`.
- **Extensão**: `aplicar_guardrails_tool()` agora reconhece tools `os_arquivo.*` e roteia para a verificação dedicada.

### `observabilidade/compliance.py`
- **Extensão**: Nova função `limpar_quarentena_arquivos()` para remoção de arquivos de quarentena após 30 dias e backups após 7 dias.

## Preservadas

Todas as regras 🟢 do `_reversa_sdd/domain.md` continuam intactas:

| Regra | Descrição | Status |
|-------|-----------|--------|
| R001 | Todo dado pertence a um `Tenant` — isolamento físico e lógico obrigatório | 🟢 Intacta |
| R006 | Ações mutáveis exigem aprovação humana via `interrupt()` | 🟢 Intacta |
| R019 | `HARNESS_TOOLS` sempre ativas — nunca aparecem na UI | 🟢 Intacta |
| R020 | Allowlist vazia = apenas `HARNESS_TOOLS` | 🟢 Intacta |
| R021 | `ToolBus.permitidas()` impõe allowlist em código | 🟢 Intacta |
| R027 | Agendamentos não entram no SystemMessage | 🟢 Intacta |
| A003 | `ferramentas` = ToolBus + tools built-in/nativas/determinísticas | 🟢 Intacta |
| D003 | "Código impõe, Prompt sugere" | 🟢 Intacta |
| TR001 | Todo `.py` tem linha `# TRACE: ...` | 🟢 Intacta |

## Modificadas

Nenhuma regra 🟢 do `_reversa_sdd/domain.md` foi alterada ou removida. As mudanças são aditivas (novos componentes, novas regras de negócio específicas da categoria `os_arquivo`).

## Regras de Negócio Novas (RN-01 a RN-08)

Consulte `_reversa_forward/010-ferramentas-os/requirements.md`, seção 4, para o catálogo completo das regras de negócio novas introduzidas por esta feature.
