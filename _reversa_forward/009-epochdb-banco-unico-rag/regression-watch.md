# Regras sob Vigilância — 009-epochdb-banco-unico-rag

> Feature: `009-epochdb-banco-unico-rag`

## Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `_reversa_sdd/domain.md` — RN-01 | EpochDB é o único armazenamento do RAG (vetor + grafo + metadados); ChromaDB, pgvector e Neo4j integralmente removidos | `presença` | `chromadb`/`neo4j`/`pgvector` aparecem em imports, settings, compose ou UI do app `rag/` |
| W002 | `_reversa_sdd/domain.md` — RN-02 | Embeddings gerados pelo app via B2 (`POST /internal/embed`); modelo local padrão; Gemini somente com política corporativa autorizadora; chave nunca sai do vault/app | `redação` | Chave de provedor exposta em env/logs/traces do serviço EpochDB; Gemini enviado sem política habilitada |
| W003 | `legacy-impact.md` — regras neo4j_* removidas | `TenantRagConfig` sem campos `neo4j_habilitado/uri/username/password`; sem tabela `rag_embeddings` | `ausência` | `neo4j_habilitado`/`neo4j_uri`/`neo4j_username`/`neo4j_password` presentes no modelo; tabela `rag_embeddings` existente |
| W004 | `legacy-impact.md` — `chroma_id` → `vetor_id` | `RagChunk.vetor_id` (unique) existe; `chroma_id` não existe mais | `redação` | Campo `chroma_id` ainda presente em `RagChunk` ou em queries |
| W005 | `legacy-impact.md` — RN-04 | EpochDB como servidor HTTP num único processo (escritor único); app e Celery conectam como clientes remotos | `presença` | Dois processos escrevendo o mesmo índice EpochDB em dev (modo embarcado com Celery worker real) |
| W006 | `legacy-impact.md` — RN-06 | Isolamento em camadas: instância física por tenant (`storage_dir/tenants/<id>`), filtro lógico `tenant_id` obrigatório, rede interna sem porta, `X-Tenant` validado por allowlist | `presença` | Busca/indexação cruzando tenant; `X-Tenant` não validado; porta do EpochDB publicada no host |
| W007 | `legacy-impact.md` — RN-07 | Corte limpo: sem migrador de dados chroma/pgvector/neo4j → EpochDB; retorno via reindexação de `RagDocumento` PENDING | `ausência` | Código de migrador/exportador chroma→EpochDB ou pgvector→EpochDB no repositório |
| W008 | `legacy-impact.md` — RN-08 | Memória privada por tenant+agente+sessão; fontes departamento/empresa opt-in por agente; empresa desabilitada por padrão | `presença` | Memória privada de uma sessão recuperada por outra sessão/agente; empresa habilitada por padrão |
| W009 | `legacy-impact.md` — RN-10 | Extração de entidades/relações passo explícito do app, separado dos embeddings; triplas validadas com proveniência/confiança/versão; `auto_extract=False` fixo | `presença` | `auto_extract=True` no EpochDB; triplas sem proveniência ou confiança fora de [0,1] |
| W010 | `legacy-impact.md` — `CAMADAS_PADRAO` removido | Sem `rag_camadas` não há fallback para as 3 camadas (empresa default deny) | `presença` | Busca consulta camadas compartilhadas sem flag explícita do agente; fallback para empresa/departamento sem opt-in |
| W011 | `legacy-impact.md` — configurações removidas | `RAG_BACKEND_VETORIAL`, `CHROMA_DB_PATH`, `NEO4J_*` ausentes de settings/env/compose | `ausência` | Qualquer uma dessas settings ainda lida ou definida |
| W012 | `legacy-impact.md` — Purge LGPD | Rota `POST /purge_tenant` do wrapper remove `storage_dir/tenants/<id>/` e dropa do registry; app nunca mexe em arquivos do serviço | `presença` | Purge de tenant A apaga dados do tenant B; app executa `rm`/`rmdir` diretamente no volume `epochdb_data` |

## Observações (sem peso de regressão)

Regras originalmente 🟡 ou 🔴 que não entram no watch principal:
- L-03: confirmar compatibilidade de dimensão, disponibilidade e licenciamento do modelo local e do Gemini escolhido.
- L-04: fonte autoritativa da política corporativa que permite/bloqueia Gemini (versão/aprovação auditada).
- L-05: validar suporte real do EpochDB para filtros compostos, persistência/proveniência de triplas, exclusão por escopo e recuperação por sessão.
- L-06: norma ISO/IEC de IA e edição aplicáveis (42001/23894 candidatas), alinhamento de controles vs certificação formal.

## Histórico de re-extrações

*Inicialmente vazio. Será preenchido pelo agente reverso quando rodar `/reversa` de novo.*

## Arquivadas

*Inicialmente vazio.*
