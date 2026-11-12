# Padrões de CI/CD

> Status: ativo · Pipeline em `.github/workflows/ci.yml`.
> Skill global: `cicd-python` (`~/.config/opencode/skills/cicd-python/`).

## Objetivo

Todo PR é verificado de forma **reprodutível** antes de merge: lint, formatação, testes e consistência de migrations.

## Gates (obrigatórios)

| Gate | Comando | Falha o PR? |
|------|---------|-------------|
| Ruff lint (crítico) | `ruff check .` (select: `E9,F63,F7,F82,F811`) | Sim |
| Ruff format (apps) | `ruff format --check <apps>/ scripts/ conftest.py manage.py` (exclui `migrations/`) | Sim |
| Ratchet de lint (dívida não cresce) | `python scripts/lint_ratchet.py` | Sim |
| Rastreabilidade (todo .py na matriz) | `python scripts/validate_traceability.py` | Sim (rode `--sync` para mapear) |
| Timeout por teste (300s, `slow` tem 3x) | `pytest-timeout` em `pytest.ini` | Sim |
| Testes | `python -m pytest -q` | Sim |
| Django check | `python manage.py check` | Sim |
| Migrations | `makemigrations --check --dry-run` | Sim (se aplicável) |

> O select do ruff começa nos erros críticos (syntax/undefined/redefined) para o CI nascer verde.
> A dívida da seleção estrita (`E,F,W,B,UP,I`) é medida por ratchet: pode cair, nunca subir
> (`scripts/lint_ratchet.py` + `scripts/lint-baseline.txt`). Decisão sobre type checker e
> ordem de pagamento da dívida: `docs/standards/qualidade-estatica.md`.
> Migrations Django ficam **fora** do format (aspas simples + geradas; o ruff 0.16 panica no diff delas).

## Jobs

```text
ci
├── lint      — uv lock --check + ruff check (crítico) + format --check (apps/, sem migrations)
├── deploy    — docker compose config + invariantes de deploy (T173/T174/T177/T178) + Dockerfile
└── test      — uv sync --frozen + django check + migrations + pytest
                (service: PostgreSQL 16)
```

- Timeouts: `lint` 10 min · `deploy` 10 min · `test` 30 min
- `deploy` falha o PR quando falta serviço no Compose, quando **mais de uma** porta é
  publicada no host, quando a rede `backend` não é `internal: true`, ou quando o
  `Dockerfile` sai do contrato (gunicorn no CMD, `collectstatic` sem `|| true`).
  Não faz `docker build` — isso é o smoke de release (`scripts/smoke_release.sh`, T194),
  que valida build + migrate one-shot + `/health/` + EpochDB + estáticos + chat autenticado e roda
  **fora do PR**, no preparo do artefato de release.
- Gestor de dependências: **uv** + `uv.lock` (`uv sync --frozen`; `uv lock --check` garante sync)
- Python: versão do `requires-python` (>=3.13)
- Sem Redis/Celery reais: `CELERY_TASK_ALWAYS_EAGER` (já em `settings/dev.py`)
- Env de CI: `DJANGO_SECRET_KEY`, `DEBUG=True`, `ALLOWED_HOSTS=localhost,127.0.0.1`
- Testes de `rag/` rodam no EpochDB embarcado (sem Postgres vetorial nem
  serviço externo)
  - Env: `POSTGRES_HOST/PORT/DB/USER/PASSWORD` (defaults locais = Docker Compose)
  - Local: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres`

## Branches e merge

- Trabalhar em `feat/*`, `fix/*`, `refatoracao/*`, `chore/*`
- **Não** push direto na branch principal
- Merge só com CI verde
- Commits: conventional (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`)

## Segredos

- Nada de `.env`, API keys ou `.vault/` no repositório
- Secrets do GitHub: variáveis de ambiente do workflow apenas
- PRs de fork: não expor secrets

## Deploy (política)

| Ambiente | Gatilho | Aprovação |
|----------|---------|-----------|
| Staging | push em `main` | automático se CI verde |
| Produção | tag `v*` ou release | approval humano |

Rollback: reverter commit/tag + `migrate` inverso quando necessário.

## Dependências e alerts

- Lockfile versionado; atualizações via PR (não push de lock solto)
- Dependabot/Renovate opcional p/ patches de segurança
- Falha de CI notifica o autor do PR

## Como o agente deve se comportar

1. Ao alterar código Python, rodar os gates locais equivalentes antes de concluir.
2. Se criar migration, garantir `makemigrations --check` limpo.
3. Nunca comentar/skipar teste para "fechar" o PR sem justificativa explícita.
4. Nunca commitar secrets para "fazer o CI passar".

## Rodar a suíte em máquina pequena (8 GB ou menos)

A suíte completa tem 119 arquivos e, por padrão, carrega Django + LangChain +
EpochDB em cada processo (~1,6 GB de pico). Em notebook/máquina com swap já
ocupado, rode **um arquivo por processo** — evita o OOM e dá controle:

```bash
# sequencial, 1 arquivo por vez
uv run python -m pytest -q app/tests/test_x.py
uv run python -m pytest -q          # padrão do CI (mais RAM)

# se um teste travar: pytest-timeout corta em 300s (pytest.ini)
# marque exceções legadas com @pytest.mark.slow (900s)
```

Testes de `rag/` rodam no EpochDB embarcado em `tmp_path` (isolado por
teste, sem resíduo): nenhum teste escreve em banco externo fora do test DB
do Django.
