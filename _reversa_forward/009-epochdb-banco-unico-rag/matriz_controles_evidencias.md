# Matriz de controles e evidências do RAG — LGPD, PL 2338/2023 e ISO/IEC

> Feature: `009-epochdb-banco-unico-rag` · T026 · Data: 2026-10-16
> Norma ISO/IEC e edição aplicáveis ainda **dependem de confirmação da empresa** (L-06):
> candidatas são **ISO/IEC 42001** (sistema de gestão de IA) e **ISO/IEC 23894**
> (gestão de risco de IA). A implementação abaixo **não equivale a certificação**
> — nenhuma certificação é alegada; cada controle registra evidência técnica
> verificável por teste.
>
> Legenda de status: `implementado` (código + teste verde) · `parcial`
> (implementado com fiação/docs pendentes) · `pendente` (fase futura do actions).

| ID | Requisito | Controle | Evidência/Teste | Responsável | Status | Base normativa |
|----|-----------|----------|-----------------|-------------|--------|----------------|
| C-01 | RF-01 | Fachada única: nenhum módulo fora de `rag/services/` importa `epochdb`/`chromadb`/`neo4j`/`pgvector` | `rag/tests/test_fachada_imports.py` | time RAG | implementado | LGPD Art. 6º VII (segurança) |
| C-02 | RF-02, RN-04, RN-06 | Servidor EpochDB em processo único; instância física por tenant + filtro lógico `tenant_id` + `X-Tenant` validado em allowlist; rede `backend` interna | `rag/tests/test_servidor_multitenant.py`, `test_matriz_isolamento_epochdb.py`, `test_compose_portas.py` | time RAG | implementado | LGPD Art. 6º VII, Art. 46; PL 2338 governança |
| C-03 | RF-09, RN-09 | Purge LGPD por tenant via `POST /purge_tenant` (para instância → remove `tenants/<id>` → dropa registry; idempotente); retenção por expiração nas 7 tabelas Django via `limpar_retidos(tenant_id, ...)` + `dry_run` | `rag/tests/test_purge_tenant.py`, `observabilidade/tests/test_retencao_tenant.py` | time RAG | parcial (fiação purge no fluxo de offboarding documentada em `docs/operacao.md` T062) | LGPD Art. 16, Art. 18 VI (eliminação) |
| C-04 | RF-03 | ChromaDB removido: dependência, `CHROMA_DB_PATH`, backend chroma, isolamento re-apontado à fachada | `test_fachada_imports.py` + `test_isolamento.py` (fachada embarcada) + `test_backend_vetorial.py` (T040/T041) | time RAG | implementado | LGPD Art. 6º VII (superfície mínima) |
| C-05 | RF-04 | pgvector removido: imagem/extensão, backend, tabela `rag_embeddings` (drop), testes sem Postgres vetorial | `rag/0010` drop (RunSQL); `test_camadas.py` + `test_isolamento_tenant.py` na fachada embarcada; suíte `rag/` 204 verdes sem pgvector (T050–T052b) | time RAG | implementado | LGPD Art. 6º VII (superfície mínima) |
| C-06 | RF-05 | Neo4j removido: serviço/env compose, campos `TenantRagConfig.neo4j_*` (+ migration), UI, módulos `neo4j/cypher/consulta_grafo/indexacao_grafo` | `test_compose_portas.py`, `test_env_e_rede.py`, `test_rag_optin.py` re-apontados (T033); `rag/0009` drop; `test_grafo_epochdb.py` (multi_hop) | time RAG | implementado | LGPD Art. 6º VII (superfície mínima) |
| C-07 | RF-06, RN-02 | Embeddings B2 pelo app (`POST /internal/embed`): local padrão; Gemini só com política corporativa; segredo nunca no EpochDB/env/logs/traces; modelo/dimensão/fingerprint validados; troca incompatível exige reindexação | `rag/tests/test_e2e_embed_local.py`, `test_e2e_embed_gemini.py`, `test_higiene_embeddings.py` | time RAG | implementado | LGPD Art. 46; PL 2338 supervisão humana |
| C-08 | RF-07 | Docs e config espelham a troca: `rag/README.md`, `docs/operacao.md`, `.env.example`, `AGENTS.md`, `qualidade-estatica.md`; matriz re-sincronizada | `validate_traceability.py --sync --inject` exit 0 (T064) | time RAG | parcial (T062–T064 na FASE 6) | ISO/IEC 42001 A.7 (documentação) — candidata |
| C-09 | RF-08 | Gates verdes por mudança + produção pronta: healthcheck `POST /stats`, smoke estendido, backup/restore do volume | CI `lint/deploy/test`, `scripts/smoke_release.sh` (T061) | time plataforma | parcial (T060/T061 na FASE 6) | ISO/IEC 42001 8 (operação) — candidata |
| C-10 | RF-10, RN-03, RN-08 | Memória privada isolada por tenant/agente/sessão; departamento/empresa opt-in por agente; empresa default deny; escopo forjado falha | `rag/tests/test_matriz_isolamento_epochdb.py`, `test_camadas.py`, `test_isolamento.py` | time RAG | implementado | LGPD Art. 6º VII–VIII, Art. 11 (dados sensíveis); PL 2338 gestão de risco |
| C-11 | RF-11, RN-02 | Política corporativa fail-closed de processamento externo (Gemini/extração); negação antes de vault/rede + evento auditado sem conteúdo/chave | `rag/tests/test_politica_modelos.py`, `test_extrator_grafo.py` | time RAG | implementado | LGPD Art. 6º VII; PL 2338 supervisão humana |
| C-12 | RF-12, RN-09, RN-10 | Proveniência (origem/chunk/extrator/confiança) preservada em chunks e triplas; atualização/exclusão sincronizada; avaliação offline Recall@k/MRR/nDCG/p95 em corpus versionado; paridade antes do corte | `rag/tests/test_avaliacao_epochdb.py` + `corpus_avaliacao_v1.json` (T024) | time RAG | implementado | PL 2338 transparência/avaliação; ISO/IEC 23894 (risco) — candidata |
| C-13 | RF-13 | Auditoria/observabilidade por tenant/agente/sessão: decisão de política, modelo/fingerprint, fontes/IDs, latência/status; sem segredos/conteúdo em spans/logs | `rag/tests/test_auditoria_rag.py` (T025) + `SecurityEvent` sem chave | time RAG | implementado | LGPD Art. 37 (registro); PL 2338 monitoramento |
| C-14 | RF-14 | Esta matriz: cada controle com requisito, evidência/teste, responsável e status; revisão da norma/edição ISO com a empresa | `rag/tests/test_matriz_controles.py` (T026) | time RAG + jurídico/empresa | parcial (L-06 aberta: confirmar norma, edição, escopo e objetivo de certificação) | LGPD Art. 50 (boas práticas); PL 2338; ISO/IEC 42001/23894 — candidatas |

> Nota de governança: a presente matriz é evidência técnica de controles, e
> **não equivale a certificação** de conformidade com LGPD, PL 2338/2023 ou
> normas ISO/IEC. Certificação formal, se desejada, exige processo próprio
> com organismo acreditado e escopo declarado pela empresa.
