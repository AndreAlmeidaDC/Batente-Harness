# Regression Watch: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Feature greenfield, sem regras 🟢 extraídas de código existente para vigiar.

## Watch

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|--------------------------|-----------------------------|---------------------|-------------------|
| (vazio — nenhuma regra 🟢 de extração ainda) | | | | |

## Observações

RFs implementados nesta feature (das specs SDD). Sem peso de regressão até que uma re-extração `/reversa` os confirme como 🟢:

| ID estável | Observação |
|------------|-----------|
| OBS-01 | RF-01 a RF-16 implementados nos 9 apps do projeto. |
| OBS-02 | Isolamento multi-tenant imposto por `TenantScopedManager` (testes em `multi_tenant/tests.py`). |
| OBS-03 | Zero-trust: allowlist de comandos, anti path-traversal e egress filter em `permissoes/`. |
| OBS-04 | BYOK + FinOps: roteador, Vault mock, gatekeeper e watchdog de custo. |
| OBS-05 | Loop com pausa humana: sessão WAITING_FOR_APPROVAL + Inbox (Aprovar/Editar/Rejeitar). |
| OBS-06 | Verificação de artefatos com limite de 3 correções (`verificacao/`). |

## Histórico de re-extrações

(Será preenchido quando `/reversa` rodar de novo sobre o código novo.)

## Arquivadas

(Em branco — sem watch items arquivados.)