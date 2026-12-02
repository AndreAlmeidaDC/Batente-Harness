# Regras sob Vigilância — 006-a2a-hub

> Feature: `006-a2a-hub`

## Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `legacy-impact.md` — Protocolo A2A | App `a2a_hub/` existe com models, views, serviços, URLs, admin, templates | `presença` | Pasta `a2a_hub/` ausente ou models `A2aAgentCard`/`A2aConnector` não encontrados |
| W002 | `legacy-impact.md` — Delegação de tarefas | Toda delegação gera registro em `A2aDelegationLog` com timestamp, ator, origem, destino, operação, resultado, latência | `presença` | Delegação sem registro de auditoria |
| W003 | `legacy-impact.md` — Isolamento por tenant | Conexões A2A escopadas por tenant no MVP | `presença` | Delegação cross-tenant sem controle explícito |
| W004 | `legacy-impact.md` — Vault | Credenciais A2A armazenadas no Vault (API Key/Bearer) | `presença` | Credenciais em texto plano no modelo ou env |
| W005 | `legacy-impact.md` — Testes | Testes de models, views e bridge existem e passam | `presença` | `a2a_hub/tests/` ausente ou testes falhando |

## Observações (sem peso de regressão)

- RN-04: cross-tenant é Fase futura com modelo de convite e permissão explícita.

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
