# Onboarding — 009-epochdb-banco-unico-rag

> Guia para um humano testar a feature pela primeira vez.
> Pré-condições: git limpo, Docker rodando, Python 3.14 + `uv`.

## 0. Antes de começar

```bash
cd ~/Documentos/Projetos/harness-pme/harness-pme
git status                  # deve estar limpo
uv sync                     # dependências (chromadb ainda presente até a Fase 4)
```

## 1. Subir a stack de dev

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres   # pgvector (após Fase 5: plain postgres)
python manage.py migrate
```

## 2. Subir o EpochDB (durante desenvolvimento)

**Forma final (após a FASE 1/6):** o serviço roda na mesma imagem da app:

```bash
docker compose up -d epochdb            # command: python manage.py epochdb_server
# ou fora do compose (modo embarcado): deixe EPOCHDB_URL vazia e a app abre instâncias locais
```

Não iniciar o `start_server` upstream diretamente para testar embeddings: isso contornaria o embedder injetado e a política do app. Usar o management command/wrapper da feature; em teste unitário, usar backend fake com `tmp_path`.

## 3. Verificar healthcheck

```bash
curl -s -X POST http://127.0.0.1:8642/stats -H 'Content-Type: application/json' -d '{}'
# esperado: 200 com JSON de estatísticas
```

## 4. Testar ponta a ponta (após FASE 2)

1. Login: `demo` / `admin123` → Super Admin.
2. Configurações → RAG: habilitar RAG; modelo local é o padrão. Gemini só aparece/funciona se a política da empresa permitir; uma negação deve bloquear a chamada antes de enviar conteúdo. O cálculo passa pelo app via `POST /internal/embed` (B2); modelo, dimensão e fingerprint precisam corresponder ao índice.
3. No agente, habilitar explicitamente as camadas que ele pode consultar: privado do agente, departamento e/ou empresa. Empresa vem desabilitada por padrão.
4. Base de conhecimento → enviar um `.txt`/`.md` pequeno (1 página).
5. Esperar `RagDocumento.status = INDEXED` (verifique pelo painel ou `python manage.py shell`).
6. Chat com o agente: pergunte algo extraível do documento → resposta deve citar a fonte e o trecho correto.

## 5. Verificar isolamento multi-tenant (D-03)

```bash
docker compose exec epochdb ls storage_dir/tenants/   # deve listar um diretório por tenant
```

- Repetir a indexação com dois agentes/sessões, além de dois tenants: memória privada não pode cruzar agente/sessão/tenant; fontes departamento/empresa só aparecem com flags explícitas. Rodar a matriz de isolamento `rag/tests/test_isolamento.py` e o teste novo T014.

## 6. Verificar embeddings B2 e egress (M04/M13)

```bash
# 1) o serviço não tem egress (rede backend interna) e não tem a chave:
docker compose exec epochdb sh -c 'wget -q -O- https://api.openai.com 2>&1 | head -1'   # deve falhar
docker compose exec epochdb env | grep -i "OPENAI\|GEMINI\|BYOK"                          # deve ser vazio

# 2) o app embute via /internal/embed (log do 1º encode):
curl -s -X POST http://127.0.0.1:8000/internal/embed/ -H 'Content-Type: application/json' \
  -d '{"tenant": "<id>", "textos": ["teste"], "consulta": false}' | python -m json.tool
# esperado: vetores, provedor/modelo, dimensão e fingerprint do índice
```

- Gemini autorizado: confirmar chamada pelo app e evento de auditoria da decisão; Gemini negado: confirmar ausência de chamada e evento de bloqueio. Em ambos os casos, EpochDB permanece sem egress.

## 7. Verificar purga LGPD (RF-09)

```bash
uv run python -m pytest -q rag/tests/test_purge_tenant.py   # após T011b
```

Ou manualmente (rota do wrapper — M07):

```bash
curl -s -X POST http://127.0.0.1:8642/purge_tenant -H 'Content-Type: application/json' \
  -d '{"tenant": "<id>", "hard": true}'                      # em dev, porta do serviço
python manage.py compliance_run --tenant <id>                # caminho completo do app
```

Conferir que `storage_dir/tenants/<id>/` foi removido e que o outro tenant continua íntegro.

## 8. Smoke de release (D-04)

```bash
./scripts/smoke_release.sh
# build → migrate one-shot → /health/ → estáticos → chat autenticado → POST /stats do epochdb
```

## 9. Gates antes de considerar pronto

```bash
uv run ruff check .
uv run ruff format --check <apps>/ scripts conftest.py manage.py
uv run python scripts/lint_ratchet.py
python manage.py makemigrations --check --dry-run
python manage.py check
python scripts/validate_traceability.py
# suíte completa: 1 arquivo por processo (máquina 8GB)
```

## 10. Rollback se algo der errado

```bash
# 1º — durante as FASEs 2→5 (D-09/M06): troca de backend por env, sem deploy
RAG_BACKEND=chroma docker compose up -d app celery    # volta imediata

# último recurso — feature inteira:
git revert <commits da feature>
python manage.py migrate   # migrações reversas M1..M3
docker compose up -d --build
# dado: apenas reindexar (corte limpo — nenhum dado legado é perdido, D-04)
```
