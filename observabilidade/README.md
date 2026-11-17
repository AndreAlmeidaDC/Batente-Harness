# observabilidade

> OpenTelemetry, compliance (anonimizacao/retencao), evals, metricas e dashboard de LLM.

**Conecta com:** agente_runtime (TraceEvent, CustoRecurso), billing_byok (providers), auditoria (dashboard)

**Segurança e governança (LGPD/PL 2338):**
- Anonimização automática após 90 dias (employee_id → hash, prompt removido)
- Retenção: 90 dias (completa) / 180 dias (total) / eliminação após 180 dias
- `LOG_CONTEUDO_CONVERSA=False` em produção (apenas metadados vão para log)
- DPIA (Relatório de Impacto) gerado automaticamente
- `limpar_retidos()` com `dry_run` — 8 tabelas incluindo SessionIO/session_io (7 originais + EpochDB purge via rota `/purge_tenant`, feature 009)
- Compliance diário via Celery beat (`compliance_diario`)

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita métricas, traces, compliance e dashboard de LLM.

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Visao Geral

```
┌─────────────────────────────────────────────────────────────┐
│                  Observabilidade                             │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │  OTEL    │ │Compliance│ │  Evals   │ │ Metrics  │       │
│  │(traces)  │ │(LGPD)    │ │(qualidade)│ │(KPIs)    │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                                                              │
│  ┌──────────────────────────────────────────────────┐       │
│  │              Arize Phoenix Dashboard               │       │
│  └──────────────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

---

## 4 Pilares

### 1. OpenTelemetry (OTEL)

Instrumentacao automatica de traces:

| Componente | Instrumentacao |
|------------|---------------|
| Django | `opentelemetry-instrumentation-django` |
| HTTPX | `opentelemetry-instrumentation-httpx` |
| LLM Calls | `callback_roteador.py` (custom) |
| Export | OTLP HTTP (Phoenix) |

### 2. Compliance (LGPD + PL 2338)

| Funcionalidade | Descricao |
|----------------|-----------|
| Anonimizacao | Remove dados pessoais de traces |
| Retencao | Limpeza automatica apos N dias |
| Classificacao | Score de risco por sessao |
| Relatorio | `compliance_run` management command |

### 3. Evals (Qualidade)

| Metrica | Descricao |
|---------|-----------|
| Relevancia | Resposta relevante para a query |
| Factuality | Resposta factual (sem alucinacao) |
| Coherence | Coherencia da resposta |
| Safety | Seguranca do conteudo |

### 4. Metrics (KPIs)

| Metrica | Descricao |
|---------|-----------|
| Latencia | Tempo medio de resposta LLM |
| Custo | Custo por sessao/agente/departamento |
| Tokens | Volume de tokens por provedor |
| Erros | Taxa de erro por provedor |
| Cache Hit | Eficiencia do cache |

---

## Compliance Run

```powershell
# Executar compliance (agendar diariamente)
uv run python manage.py compliance_run

# Com opcoes
uv run python manage.py compliance_run --tenant <id> --dias 60
```

| Acao | Descricao |
|------|-----------|
| Anonimizacao | Remove/mascara dados pessoais |
| Retencao | Deleta registros antigos |
| Classificacao | Atualiza score de risco |

---

## Arize Phoenix

Dashboard de observabilidade LLM:

| Feature | Descricao |
|---------|-----------|
| Traces | Visualizacao de traces completos |
| Tokens | Uso por modelo/provedor |
| Cost | Custo estimado por trace |
| Latency | Distribuicao de latencia |
| Comparacao | Comparar versoes de prompts |

**Porta:** `6006` (via docker-compose)

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | TraceEvent, CustoRecurso |
| billing_byok | Provedores LLM |
| auditoria | Dashboard de conformidade |
| permissoes | SecurityEvent |

---

## Testes

```powershell
uv run python -m pytest observabilidade/tests/ -v
```
