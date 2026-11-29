---
schema_version: 1
id: OPP-20261129-IAMA
verb: simplify
state: applied
safety_net:
  kind: characterization
  green_before: false
  green_after: true
preservation:
  method: tests
  evidence:
    - CHG-001.diff
    - before-after/measurement.md
measurement:
  before: 4 checagens/inserções no set por memória (chave + prefixo de 300)
  after: 2 checagens/inserções no set por memória (só a chave)
change_set:
  - chg: CHG-001
    file: memoria_agentica/services/fachada.py
    purpose: Remove a deduplicação por prefixo, redundante com a chave completa.
approval:
  by: user
  at: 2026-11-29T15:30:00-03:00
reversible_via: [CHG-001.diff]
---

# Remover deduplicação morta na injeção de contexto

## Antes

`injetar_contexto` checava `chave`, depois `chave[:300]`, e adicionava os dois
valores ao mesmo set. A segunda checagem nunca bloqueava nada que a primeira já
não bloqueasse, e podia descartar conteúdo distinto com prefixo igual.

## Depois

Só a chave normalizada é checada e inserida.

## Rede de segurança

`green_before: false` pelas falhas pré-existentes da suíte de memória
(BUG-20261129-JZJV), corrigidas na mesma sessão. Depois: `memoria_agentica/tests`
verde.

> O `CHG-001.diff` desta pasta é compartilhado com OPP-20261129-647Y
> (mesmo arquivo `fachada.py`).
