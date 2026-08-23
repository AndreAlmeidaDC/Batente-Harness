# Onboarding: App RAG Híbrido

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Sessão: 002-app-rag-hybrido

## Pré-requisitos

- Projeto Harness Base PME com `uv` (deps do app `rag` adicionadas em `pyproject.toml`).
- PostgreSQL e Celery/Redis rodando (base do Harness).
- Neo4j Enterprise 5.26.9 via docker-compose (APOC + GDS) — subir antes dos testes de grafo.

## Passo a passo

1. **Subir Neo4j local**

   ```powershell
   docker compose up -d neo4j
   ```

   Confirmar conexão Bolt em `neo4j://localhost:7687` (usuário `neo4j`).

2. **Instalar dependências do app `rag`**

   ```powershell
   uv sync
   ```

3. **Configurar variáveis do motor** em `.env` (referências, não valores em código):

   ```
   NEO4J_URI=neo4j://localhost:7687
   NEO4J_USERNAME=neo4j
   NEO4J_PASSWORD=<definida no docker-compose>
   CHROMA_DB_PATH=data/chroma_db
   ```

   As chaves LLM vêm do Vault via `billing_byok.services.roteador.RoteadorLLM` (não definir chave direto no `.env` do motor).

4. **Criar e aplicar migrações**

   ```powershell
   uv run python manage.py makemigrations rag
   uv run python manage.py migrate
   ```

5. **Registrar um departamento de teste** (via admin ou shell) e subir um corpus de exemplo (PDF + planilha) no app.

6. **Rodar o pipeline de indexação**

   ```powershell
   uv run python manage.py shell -c "from rag.pipeline import indexar_documento; print(indexar_documento(<department_id>, '<caminho_do_arquivo>'))"
   ```

7. **Executar debug por etapa**

   ```powershell
   uv run python manage.py shell -c "from rag.pipeline import debug_pipeline; print(debug_pipeline(<department_id>, 'pergunta de teste'))"
   ```

   Verificar saída estruturada: chunks, embeddings, schema, entidades, recuperação vetorial/grafo, resposta.

8. **Testar isolamento cross-department**

   Consultar a partir de um departamento diferente e confirmar retorno vazio + log de segurança.

9. **Rodar a suíte de testes**

   ```powershell
   uv run python -m pytest
   ```

## Verificação do critério de pronto

- [ ] `debug_pipeline` retorna saída por etapa.
- [ ] Perguntas-teste sobre corpus real respondidas com fonte citada (vetor + grafo).
- [ ] Cross-department retorna vazio + log de segurança.
- [ ] `python manage.py check` limpo; testes verdes.

## Problemas comuns

- **Neo4j não conecta:** confirmar docker-compose ativo, porta 7687 livre e credenciais.
- **ChromaDB lento:** usar corpus pequeno na primeira validação; embeddings em CPU são esperados em lote.
- **Chave LLM ausente:** configurar TenantByokConfig para o tenant do departamento (via roteador + Vault).

---
Gerado por reversa-plan em 2026-08-19
Sessão: 002-app-rag-hybrido