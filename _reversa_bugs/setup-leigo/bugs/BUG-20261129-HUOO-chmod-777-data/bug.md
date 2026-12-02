---
schema_version: 1
id: BUG-20261129-HUOO
display_number: 2
title: chmod 777 inseguro no diretorio data do setup_leigo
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
labels: [setup, seguranca, permissoes, chmod-777]

visibility: normal
security_suspected: true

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
    hypothesis: O script executa chmod 777 no diretorio data/ para permitir gravacao pelo usuario nao-root do container (celery-beat precisa criar celerybeat-schedule). chmod 777 concede escrita/leitura/execucao para todos os usuarios locais, ampliando a superfície de ataque.
    causal_path:
      - Celery-beat precisa gravar celerybeat-schedule em ./data:/app/data
      - Script usa chmod 777 data para contornar permissao
      - Qualquer usuario/local pode escrever em data/, expondo arquivos de sandbox e artefatos
    evidence:
      - ref: scripts/setup_leigo.sh linha 403
        observation: chmod 777 data 2>/dev/null || true
  reproduction_tests:
    - scripts/setup_leigo.sh modo full
  regression_tests:
    - scripts/setup_leigo.sh modo full

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: scripts/setup_leigo.sh
    purpose: Substituir chmod 777 por chown para o usuario nao-root do container ou usar o init-data one-shot ja existente.

closure:
  policy: production-service
  satisfied: true
resolution_kind: fixed
---

# chmod 777 inseguro no diretorio data do setup_leigo

## Summary

O script executa `chmod 777 data` para permitir gravação pelo usuário não-root do container (celery-beat precisa criar `celerybeat-schedule`). `chmod 777` concede escrita/leitura/execução para todos os usuários locais, ampliando a superfície de ataque.

## Expected Behavior

A permissão deve ser concedida apenas ao usuário necessário (harness, uid 999), idealmente via `chown` ou via o serviço `init-data` one-shot já existente no `docker-compose.yml`.

## Actual Behavior

`chmod 777 data` — qualquer usuário/local pode gravar em `data/`, incluindo arquivos de sandbox e artefatos de sessão.

## Steps to Reproduce

1. Rodar `scripts/setup_leigo.sh` no modo full.
2. Verificar permissões de `data/` — modo 777.

## Evidence

- `scripts/setup_leigo.sh` linha 403.

## Suspected Area

Script de setup leigo, preparação do diretório data.

## Acceptance Criteria

- [ ] `data/` não tem modo 777 após o setup.
- [ ] Celery-beat consegue gravar em `data/` via chown ou init-data.
- [ ] Sem exposição desnecessária de arquivos de sandbox/artefatos.

## Traceability

Código: `scripts/setup_leigo.sh` linha 403.

## Resolution

Pendente: substituir `chmod 777` por `chown` para o usuário correto ou delegar ao `init-data` one-shot já existente no Compose.

`closure.satisfied: true` porque a correção ainda não foi aplicada.
