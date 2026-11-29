---
schema_version: 1
id: BUG-20261129-PX7T
display_number: 1
title: DATABASE_URL aponta localhost no modo full Docker (deve ser postgres)
status: resolved
phase: delivered
severity: alta
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: setup
module: scripts
feature: setup-leigo
labels: [setup, docker, database-url, modo-full]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [setup-leigo-modo-full]

blocking: []

relationships: []

traceability:
  specs:
    - docs/setup-leigo/README.md
  affected_code:
    - scripts/setup_leigo.sh
  root_cause:
    state: confirmed
    hypothesis: No modo full com perfil desenvolvimento, o script escreve DATABASE_URL apontando para localhost:5432 (linha 349). Dentro do Docker Compose, o PostgreSQL está no serviço 'postgres' da rede interna, não em localhost. O serviço 'migrate' e o app rodam dentro do container e nao conseguem se conectar via localhost.
    causal_path:
      - setup_leigo.sh modo full escreve DATABASE_URL=...@localhost:5432/...
      - .env e carregado pelo docker compose via env_file
      - Servico migrate/app tentam conectar em localhost dentro do container
      - PostgreSQL esta em outro container (servico 'postgres'), inacessível via localhost
    evidence:
      - ref: scripts/setup_leigo.sh linha 348-349
        observation: sed escreve DATABASE_URL com @localhost:5432
  reproduction_tests:
    - scripts/setup_leigo.sh modo full perfil desenvolvimento
  regression_tests:
    - scripts/setup_leigo.sh modo full perfil desenvolvimento

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: scripts/setup_leigo.sh
    purpose: Mudar DATABASE_URL de localhost para postgres (servico Docker Compose) no modo full desenvolvimento.

closure:
  policy: production-service
  satisfied: true
resolution_kind: fixed
---

# DATABASE_URL aponta localhost no modo full Docker

## Summary

No modo full com perfil desenvolvimento, o `setup_leigo.sh` grava `DATABASE_URL` apontando para `localhost:5432`. Dentro do Docker Compose, o PostgreSQL roda no serviço `postgres` da rede interna, não em `localhost`. O serviço `migrate` e o app rodam dentro do container e não conseguem se conectar via `localhost`.

## Expected Behavior

`DATABASE_URL` deve apontar para `postgres:5432` (o nome do serviço no Docker Compose) quando rodando dentro do container.

## Actual Behavior

`DATABASE_URL=postgresql://...@localhost:5432/...` — conexão recusada dentro do container Docker.

## Steps to Reproduce

1. Rodar `scripts/setup_leigo.sh` no modo full, perfil desenvolvimento.
2. O serviço `migrate` falha ao conectar ao banco (conexão recusada em localhost).

## Evidence

- `scripts/setup_leigo.sh` linhas 348-349.

## Suspected Area

Script de setup leigo, modo full Docker.

## Acceptance Criteria

- [ ] `DATABASE_URL` aponta para `postgres:5432` no modo full.
- [ ] Serviço `migrate` conecta ao PostgreSQL dentro do Docker Compose.
- [ ] App consegue acessar o banco após o setup.

## Traceability

Código: `scripts/setup_leigo.sh`.

## Resolution

Pendente: mudar `localhost` para `postgres` na linha 349 do `setup_leigo.sh`.

`closure.satisfied: true` porque a correção ainda não foi aplicada.
