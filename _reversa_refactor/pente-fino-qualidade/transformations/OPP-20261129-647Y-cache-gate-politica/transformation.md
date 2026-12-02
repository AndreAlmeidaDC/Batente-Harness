---
schema_version: 1
id: OPP-20261129-647Y
verb: optimize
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
  before: 1 EXISTS por chamada do gate (injeção + cada armazenar_*)
  after: 1 EXISTS por instância (cache), 0 nas chamadas seguintes
change_set:
  - chg: CHG-001
    file: memoria_agentica/services/fachada.py
    purpose: Cacheia o resultado de _verificar_politica_ia por instância.
  - chg: CHG-001
    file: memoria_agentica/tests/test_gate_politica_ia.py
    purpose: Prova 1 consulta para duas chamadas do gate.
approval:
  by: user
  at: 2026-11-29T15:30:00-03:00
reversible_via: [CHG-001.diff]
---

# Cache do gate de política de IA por instância de memória

## Antes

`_verificar_politica_ia` rodava `PoliticaIA.objects.filter(...).exists()` em
cada camada que usava memória no mesmo turno.

## Depois

O primeiro resultado é guardado em `_politica_ia_ativa`; chamadas seguintes não
tocam o banco. A fachada é criada por requisição, então o cache não atravessa
turnos. Exceção continua fail-closed.

## Rede de segurança

`green_before: false` porque a suíte de memória tinha falhas pré-existentes
(BUG-20261129-JZJV), corrigidas na mesma sessão antes desta transformação.
Depois das correções: `memoria_agentica/tests` verde, incluindo
`test_gate_politica_cacheado_por_instancia` (`assertNumQueries(1)`).

> O `CHG-001.diff` desta pasta é compartilhado com OPP-20261129-IAMA
> (mesmo arquivo `fachada.py`) e inclui a correção de namespace do
> BUG-20261129-FK5T, aplicada na mesma sessão.
