# observabilidade

> OpenTelemetry, compliance (anonimizacao/retencao), evals, metricas e dashboard de LLM.

**Conecta com:** agente_runtime (TraceEvent, CustoRecurso), billing_byok (providers), auditoria (dashboard)

---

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
