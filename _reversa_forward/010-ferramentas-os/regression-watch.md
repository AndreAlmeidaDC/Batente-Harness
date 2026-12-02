# Regression Watch — ferramentas_os (010-ferramentas-os)

> Feature: `010-ferramentas-os` — Tools de Manipulação de Arquivos do SO

## Observações

Nenhuma regra 🟢 do `_reversa_sdd/domain.md` foi modificada ou removida por esta feature. Todas as mudanças são aditivas (novos componentes, novas regras de negócio específicas da categoria `os_arquivo`). Conforme a política do `reversa-coding`, regras originalmente 🟡 ou 🔴 vão para observações sem peso de regressão.

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|------------------------------|---------------------|-------------------|
| W-001 | `_reversa_sdd/ferramentas_os/design.md#resolver_caminho` | `resolver_caminho` deve bloquear caminhos fora de `RaizAutorizada` | Execução de `test_resolver_caminho.py` | `CaminhoBloqueado` não levantado para caminho fora da raiz |
| W-002 | `_reversa_sdd/ferramentas_os/design.md#Fluxo Sandbox-First` | Aplicação de mutação requer `hash_antes` igual ao do FS real | Execução de `test_toctou.py` | Aplicação prossegue com arquivo modificado entre aprovação e aplicação |
| W-003 | `_reversa_sdd/ferramentas_os/requirements.md#RF-12` | Rate limit de 60 op/min por sessão | Execução de `test_toctou.py` (`test_rate_limit_bloqueia_apos_limite`) | 61ª operação não levanta `RateLimitExcedido` |
| W-004 | `_reversa_sdd/ferramentas_os/design.md#Fluxo Sandbox-First` | Lock exclusivo por caminho (`fcntl.flock`) | Execução de `test_toctou.py` (`test_lock_exclusivo_bloqueia_concorrencia`) | Dois processos adquirem o mesmo lock simultaneamente |
| W-005 | `_reversa_sdd/domain.md#R001` | Isolamento por tenant em todas as operações de arquivo | Execução de `test_resolver_caminho.py` (`test_resolver_caminho_isolamento_multi_tenant`) | Tenant A acessa arquivo na raiz do tenant B |
| W-006 | `agente_runtime/grafo/politica_guardrails.py#verificar_tool_os_arquivo` | Sem categoria `sistema_arquivos` na política → tools `os_arquivo` bloqueadas | Teste de unidade da função | Tools `os_arquivo` executadas sem política ativa |

## Histórico de Re-Extrações

<!-- Esta seção será preenchida pelo agente reverso quando rodar `/reversa` de novo. -->

## Arquivadas

<!-- Esta seção será preenchida quando watch items forem resolvidos ou desativados. -->
