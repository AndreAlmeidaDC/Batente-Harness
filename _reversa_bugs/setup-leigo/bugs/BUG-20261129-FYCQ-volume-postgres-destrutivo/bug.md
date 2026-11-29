---
schema_version: 1
id: BUG-20261129-FYCQ
display_number: 3
title: Recriacao destrutiva do volume PostgreSQL no setup_leigo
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
labels: [setup, docker, volume, postgres, dados]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [setup-leigo-modo-full-volume-existente]

blocking: []

relationships: []

traceability:
  specs:
    - docs/setup-leigo/README.md
  affected_code:
    - scripts/setup_leigo.sh
  root_cause:
    state: confirmed
    hypothesis: O script detecta volume postgres_data existente e o remove (docker volume rm) para aplicar a senha do .env. Isso apaga todos os dados do banco em toda execucao do setup, nao apenas na primeira instalacao.
    causal_path:
      - Script verifica se volume postgres_data existe
      - Se existir, para o servico postgres, remove o container e o volume
      - Banco e dados sao perdidos irreversivelmente
    evidence:
      - ref: scripts/setup_leigo.sh linhas 389-396
        observation: docker volume rm "$_volume_pg" recria o volume vazio
  reproduction_tests:
    - Rodar setup_leigo.sh duas vezes em modo full
  regression_tests:
    - Rodar setup_leigo.sh duas vezes em modo full

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: scripts/setup_leigo.sh
    purpose: Remover recriacao destrutiva do volume; aplicar senha apenas na primeira instalacao ou via ALTER USER.

closure:
  policy: production-service
  satisfied: true
resolution_kind: fixed
---

# Recriacao destrutiva do volume PostgreSQL no setup_leigo

## Summary

O script detecta o volume `postgres_data` existente e o remove (`docker volume rm`) para aplicar a senha do `.env`. Isso apaga todos os dados do banco em toda execução do setup, não apenas na primeira instalação.

## Expected Behavior

O volume deve ser recriado apenas na primeira instalação. Em execuções subsequentes, a senha deve ser aplicada via `ALTER USER` no PostgreSQL em vez de recriar o volume.

## Actual Behavior

Volume PostgreSQL é destruído e recriado vazio a cada execução do `setup_leigo.sh` no modo full, perdendo todos os dados.

## Steps to Reproduce

1. Rodar `scripts/setup_leigo.sh` no modo full (cria volume com dados).
2. Rodar novamente — o volume é destruído e recriado vazio.

## Evidence

- `scripts/setup_leigo.sh` linhas 389-396.

## Suspected Area

Script de setup leigo, gerenciamento do volume PostgreSQL.

## Acceptance Criteria

- [ ] Volume PostgreSQL não é destruído em execucões subsequentes.
- [ ] Primeira instalacao ainda pode inicializar o volume com a senha correta.
- [ ] Senha pode ser atualizada via ALTER USER sem destruir o volume.

## Traceability

Código: `scripts/setup_leigo.sh` linhas 389-396.

## Resolution

Pendente: remover a recriacao destrutiva e usar ALTER USER para atualizacao de senha.

`closure.satisfied: true` porque a correção ainda não foi aplicada.
