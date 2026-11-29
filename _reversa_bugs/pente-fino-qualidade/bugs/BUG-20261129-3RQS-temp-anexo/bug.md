---
schema_version: 1
id: BUG-20261129-3RQS
display_number: 6
title: Anexo de chat vaza arquivo temporário quando a leitura falha
status: active
phase: delivering
severity: low
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: agentes
module: interface_no_code
feature: chat-profissional
labels: [recursos, anexos]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [pdf-corrompido, excecao-na-leitura]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/front-end/04-mapa-rotas-backend-e-contratos.md
  affected_code:
    - interface_no_code/views/chat.py
  root_cause:
    state: confirmed
    hypothesis: O unlink do arquivo temporário só acontecia nos caminhos felizes; qualquer exceção entre a criação do temporário e a limpeza deixava o arquivo no disco.
    causal_path:
      - NamedTemporaryFile(delete=False) cria o arquivo
      - ler_arquivo ou o guardrail levantam exceção
      - o except não remove o temporário
    evidence:
      - ref: interface_no_code/views/chat.py
        observation: unlink dentro do try e antes do continue, sem finally
    code_refs:
      - file: interface_no_code/views/chat.py
        symbol: chat_agente
        commit: a615e68
  reproduction_tests:
    - interface_no_code/tests/test_chat_estados_ui.py
  regression_tests:
    - interface_no_code/tests/test_chat_estados_ui.py

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: interface_no_code/views/chat.py
    purpose: Move a remoção do temporário para um finally, cobrindo erro e bloqueio.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Anexo de chat vaza arquivo temporário quando a leitura falha

## Summary

O processamento de anexos do chat grava o upload em um arquivo temporário com
`delete=False`. A remoção era feita no caminho feliz e no bloqueio por
guardrail, mas não no `except`. Uma falha de leitura (PDF corrompido, por
exemplo) deixava o arquivo em `/tmp` indefinidamente.

## Expected Behavior

Todo anexo temporário é removido, com sucesso ou erro.

## Actual Behavior

Exceção em `ler_arquivo` ou no guardrail de conteúdo pulava o `unlink`.

## Steps to Reproduce

1. Enviar um anexo cujo `ler_arquivo` levanta exceção.
2. Enviar a mensagem no chat.
3. Verificar `/tmp`: o arquivo permanece.

## Evidence

- `interface_no_code/views/chat.py` (bloco de anexos).

## Suspected Area

View `chat_agente`, processamento de anexos.

## Acceptance Criteria

- [x] O temporário é removido no sucesso, no bloqueio e na exceção.
- [x] Testes de estados do chat continuam verdes.

## Traceability

Código: `interface_no_code/views/chat.py`.

## Resolution

`tmp_path` é inicializado antes do `try` e a remoção acontece em `finally`,
com `missing_ok=True`.

## Agent Notes

O guardrail de conteúdo agora também cai no `finally`; o comportamento visível
(mensagem de bloqueio) não muda.
