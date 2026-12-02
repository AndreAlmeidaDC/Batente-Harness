---
schema_version: 1
id: BUG-20261202-E5IQ
display_number: 1
title: EmbedderRemoto não aceita is_query do EpochDB 1.14 — indexação e busca falham
status: active
phase: delivering
severity: high
priority: P1
created: 2026-12-02
updated: 2026-12-02

origin:
  type: inspection
  external_ref: null

area: rag-conhecimento
module: rag
feature: rag-hibrido
labels: []

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [modelo-local-em-cache, indexacao-ou-busca-com-epochdb-1.14]

blocking: []

relationships: []

traceability:
  specs:
    - docs/rag/README.md
    - rag/services/embedder_proxy.py
  affected_code:
    - rag/services/embedder_proxy.py
    - rag/tests/test_e2e_embed_local.py
  root_cause:
    state: confirmed
    hypothesis: O SDK do EpochDB 1.14 passou a chamar `embedder.encode(text, is_query=..., normalize_embeddings=...)`, mas o adaptador do app (`EmbedderRemoto`) só aceitava `normalize_embeddings`. O kwarg explícito derrubava toda indexação/consulta com TypeError. O defeito ficou escondido porque o E2E que o exercita exige o modelo de 2,2 GB em cache e, sem ele, morria antes no download (timeout de 300s).
    causal_path:
      - EpochDB 1.14 chama encode(text, is_query=False, normalize_embeddings=True) ao gravar
      - EpochDB 1.14 chama encode(query, is_query=True, normalize_embeddings=True) ao buscar
      - EmbedderRemoto.encode não declara is_query
      - TypeError em toda indexação e em toda consulta vetorial
    evidence:
      - ref: .venv/lib/python3.13/site-packages/epochdb/api/db.py
        observation: "emb = embedder.encode(text, is_query=False, normalize_embeddings=True)"
      - ref: .venv/lib/python3.13/site-packages/epochdb/api/db.py
        observation: "emb = embedder.encode(query, is_query=True, normalize_embeddings=True)"
      - ref: rag/tests/test_e2e_embed_local.py
        observation: "TypeError: EmbedderRemoto.encode() got an unexpected keyword argument 'is_query'"
  reproduction_tests:
    - rag/tests/test_e2e_embed_local.py::test_indexacao_e_query_locais_compartilham_o_mesmo_indice
  regression_tests:
    - rag/tests/test_embedder_remoto.py
    - rag/tests/test_e2e_embed_local.py

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: rag/services/embedder_proxy.py
    purpose: encode/encode_batch aceitam is_query; o explícito prevalece sobre o ContextVar
  - id: CHG-002
    kind: test
    artifact: rag/tests/test_embedder_remoto.py
    purpose: Contrato do is_query (explícito nos dois sentidos + encode_batch) sem modelo
  - id: CHG-003
    kind: test
    artifact: rag/tests/test_e2e_embed_local.py
    purpose: Não virar gate vermelho sem o modelo; slow + skip explicativo, download opt-in

change_risk:
  classification: baixa
  reasons:
    - Assinatura retrocompatível (is_query opcional, default do ContextVar)
    - O valor explícito corrige o prefixo e5 de consulta, que antes dependia do contexto
    - Cobertura offline do contrato, além do E2E com modelo real

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# EmbedderRemoto não aceita is_query do EpochDB 1.14 — indexação e busca falham

## Summary

Com o modelo local em cache, a indexação (`guardar`) e a busca
(`consultar`) do RAG falham com:

```
TypeError: EmbedderRemoto.encode() got an unexpected keyword argument 'is_query'
```

## Expected Behavior

O adaptador HTTP do app implementa o protocolo que o EpochDB espera:
`encode(texto, is_query=..., normalize_embeddings=...)`, com `is_query`
distinguindo texto de consulta (prefixo `query:`) de texto de documento
(prefixo `passage:`).

## Actual Behavior

`EmbedderRemoto.encode` aceitava apenas `normalize_embeddings`. O SDK do
EpochDB 1.14 chama `encode(..., is_query=...)` nos quatro caminhos de
embedding usados pelo app (gravação avulsa, gravação em lote, consulta e
busca no vectorstore), então toda operação vetorial quebrava.

## Steps to Reproduce

1. Garanta o modelo local em cache (`intfloat/multilingual-e5-large`).
2. Rode `pytest rag/tests/test_e2e_embed_local.py::test_indexacao_e_query_locais_compartilham_o_mesmo_indice`.
3. Antes da correção: `TypeError` dentro de `epochdb/api/db.py`.

## Evidence

- `epochdb/api/db.py:214` e `:489` — `encode(..., is_query=...)`.
- `epochdb/engine.py:983` e `:1084` — mesmo contrato no engine.

## Acceptance Criteria

- [x] `encode` e `encode_batch` aceitam `is_query` sem quebrar chamadas antigas.
- [x] `is_query` explícito prevalece sobre `usar_modo_embedding`.
- [x] Contrato coberto por teste offline (sem modelo).
- [x] E2E com modelo real verde quando o modelo está em cache.
- [ ] Entrega (commit/merge) e janela de observação.

## Traceability

Specs: `docs/rag/README.md` (§3, modelo local e cache).
Código afetado: `rag/services/embedder_proxy.py`.
Testes de reprodução/regressão: `rag/tests/test_e2e_embed_local.py`,
`rag/tests/test_embedder_remoto.py`.

## Resolution

`encode(texto, is_query=None, normalize_embeddings=True)` e
`encode_batch(textos, is_query=None)`:

- `is_query is None` → usa o contexto de `usar_modo_embedding` (compatível);
- `is_query` explícito → prevalece (corrige o prefixo e5 quando o SDK
  chama fora de contexto).

Prova: `rag/tests/test_embedder_remoto.py` + `test_e2e_embed_local.py` —
13 passed.

### Gate de CI que também caiu

O E2E baixava 2,2 GB na primeira execução e estourava o `--timeout=300`
do `pytest.ini`, derrubando a suíte inteira (não apenas o teste). Agora:

- `pytest.mark.slow` (timeout 900s);
- skip explicativo quando o modelo não está em cache;
- `RAG_E2E_BAIXAR_MODELO=1` autoriza o download.

O contrato do `is_query` continua coberto sem modelo, o que é o gate
confiável; o E2E fica como validação real quando o cache existe.

## Agent Notes

O `is_query` explícito também é uma correção de qualidade: antes, uma
consulta feita fora do bloco `usar_modo_embedding("consulta")` recebia o
prefixo `passage:` e degradava o recall. O ContextVar segue como fallback
para chamadas antigas do próprio app.
