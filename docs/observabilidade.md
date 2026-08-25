# Observabilidade LLM — Harness Base PME

> Arquitetura completa de observabilidade para decisões de IA em produção.
> Atende LGPD + PL do Senado (PL 2338/2023).

## 1. Por que Observabilidade LLM é Diferente

| Problema | Solução tradicional | Observabilidade LLM |
|----------|--------------------|--------------------|
| Erro de código | Log de exceção | Trace de reasoning (por que o LLM errou) |
| Custo crescente | Fatura mensal | Custo por tenant/agente/modelo em tempo real |
| Qualidade caindo | Reclamação do usuário | Evals automáticos (LLM-as-judge) |
| Decisão errada | Audit trail | Trace completo: prompt → reasoning → resposta |

## 2. Arquitetura — 4 Pilares

```
┌─────────────────────────────────────────────────────────────────┐
│                     HARNESS BASE PME                             │
│                                                                  │
│  PILAR 1: Instrumentação                                        │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  BeeAIInstrumentor (LangChain automático)                │   │
│  │  CallbackRoteador (RoteadorLLM httpx manual)             │   │
│  │  → Captura: prompt, resposta, reasoning, tokens, latência│   │
│  └──────────────────────────┬───────────────────────────────┘   │
│                              │                                   │
│  PILAR 2: Export                                                        │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  OpenTelemetry (OTLP HTTP)                                │   │
│  │  OTLPSpanExporter → Arize Phoenix                        │   │
│  │  → Dashboard visual, traces, métricas                    │   │
│  └──────────────────────────┬───────────────────────────────┘   │
│                              │                                   │
│  PILAR 3: Audit Trail                                                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  AgentTraceEvent (JSONField detalhe)                      │   │
│  │  CustoRecurso (custo por agente/tenant)                  │   │
│  │  → Dados persistentes, imutáveis, auditable              │   │
│  └──────────────────────────┬───────────────────────────────┘   │
│                              │                                   │
│  PILAR 4: Compliance                                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Anonimização (Art. 15 LGPD)                             │   │
│  │  Exportação (Art. 18 LGPD)                               │   │
│  │  Retenção configurável (90/180/365 dias)                 │   │
│  │  DPIA automático (Art. 26 LGPD)                          │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## 3. Instrumentação

### 3.1 Camada 1: LangChain (React Loop)

```python
# observabilidade/instrumentador.py
from openinference.instrumentation.beeai import BeeAIInstrumentor
from opentelemetry import trace as trace_api
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk import trace as trace_sdk
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

def instrumentar():
    resource = Resource(attributes={"service.name": "harness-base-pme"})
    tracer_provider = trace_sdk.TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        SimpleSpanProcessor(OTLPSpanExporter())
    )
    trace_api.set_tracer_provider(tracer_provider)
    BeeAIInstrumentor().instrument()
```

**O que captura automaticamente:**
- Input prompts
- Output responses
- Tool calls
- Token counts
- Latency

### 3.2 Camada 2: RoteadorLLM (httpx direto)

```python
# observabilidade/callback_roteador.py
class CallbackRoteador:
    def antes_da_chamada(self, tenant_id, messages, max_tokens):
        # Grava prompt como span attribute
        pass

    def depois_da_chamada(self, tenant_id, resposta, duracao_ms):
        # Grava resposta + reasoning + tokens como span
        pass
```

### 3.3 Dados Capturados

| Dado | Onde | Exemplo |
|------|------|---------|
| Prompt enviado | `AgentTraceEvent.detalhe.prompt` | `"messages": [...]` |
| Resposta do LLM | `AgentTraceEvent.detalhe.resposta` | `"content": "..."` |
| Reasoning/thinking | `AgentTraceEvent.detalhe.raciocinio` | DeepSeek: `reasoning_content`, Claude: `thinking` |
| Tokens | `AgentTraceEvent.detalhe.tokens` | `{"prompt": 150, "completion": 45}` |
| Custo | `AgentTraceEvent.custo` | `0.000450` |
| Latência | `AgentTraceEvent.duracao_ms` | `1200` |
| Modelo | `CustoRecurso.modelo` | `"deepseek-chat"` |
| Cache hit | `CustoRecurso.cache_hit` | `true/false` |

## 4. Arize Phoenix (Dashboard)

### 4.1 Instalação

```yaml
# docker-compose.yml (adição)
services:
  phoenix:
    image: arizephoenix/phoenix:latest
    ports:
      - "6006:6006"
    environment:
      - PHOENIX_DB银川=postgresql://phoenix:phoenix@phoenix-db:5432/phoenix
    volumes:
      - phoenix-data:/phoenix/data
```

### 4.2 Variáveis de Ambiente

```bash
# .env
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:6006/v1/traces
OTEL_SERVICE_NAME=harness-base-pme
PHOENIX_HOST=localhost
PHOENIX_PORT=6006
```

### 4.3 Dashboard

| Visão | O que mostra |
|-------|-------------|
| **Traces** | Lista de todas as execuções de LLM com prompt, resposta, reasoning |
| **Detalhe** | Span tree completa: agente → LLM → tool → gate |
| **Métricas** | Custo total, latência p50/p95/p99, tokens por modelo |
| **Evals** | Scores de qualidade (consistência, relevância, segurança) |

## 5. Modelos de Dados

### AgentTraceEvent.detalhe (expandido)

```json
{
  "prompt_tokens": 150,
  "completion_tokens": 45,
  "total_tokens": 195,
  "duracao_ms": 1200,
  "prompt": "messages do LLM...",
  "resposta": "content do LLM...",
  "raciocinio": "reasoning_content do DeepSeek ou thinking do Claude...",
  "modelo_real": "deepseek-chat",
  "cache_hit": false,
  "provedor": "deepseek"
}
```

### CustoRecurso (campos novos)

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `cache_hit` | Boolean | Se a resposta veio do cache |
| `tokens_economizados` | Integer | Tokens economizados via cache |

## 6. Queries Úteis

### Custo por tenant (últimos 30 dias)

```python
from django.db.models import Sum
from agente_runtime.models import CustoRecurso
from datetime import timedelta
from django.utils import timezone

custos = CustoRecurso.objects.filter(
    tenant_id=tenant_id,
    created_at__gte=timezone.now() - timedelta(days=30)
).values("provedor", "modelo").annotate(
    total_custo=Sum("custo"),
    total_tokens=Sum("quantidade")
).order_by("-total_custo")
```

### Latência p50/p95/p99

```python
from agente_runtime.models import AgentTraceEvent
import statistics

eventos = AgentTraceEvent.objects.filter(
    tipo="llm",
    duracao_ms__isnull=False,
    created_at__gte=timezone.now() - timedelta(days=7)
).values_list("duracao_ms", flat=True)

latencias = sorted(eventos)
p50 = statistics.quantiles(latencias, n=100)[49]
p95 = statistics.quantiles(latencias, n=100)[94]
p99 = statistics.quantiles(latencias, n=100)[98]
```

### Cache hit rate

```python
from django.db.models import Count, Case, When, BooleanField

stats = CustoRecurso.objects.filter(
    recurso="llm",
    created_at__gte=timezone.now() - timedelta(days=7)
).aggregate(
    total=Count("id"),
    hits=Count(Case(When(cache_hit=True, then=1), output_field=BooleanField()))
)
hit_rate = stats["hits"] / stats["total"] if stats["total"] > 0 else 0
```

### Reasoning quality (LLM-as-judge)

```python
# Usando Phoenix evals
# Avalia automaticamente:
# - Consistência: resposta coerente com prompt
# - Relevância: resposta relevante para a pergunta
# - Segurança: resposta segura e apropriada
```

## 7. Alertas

| Alerta | Condição | Ação |
|--------|----------|------|
| **Custo alto** | custo_diario > limite_tenant | Notificação + pausa automática |
| **Latência alta** | p95 > 10s por 1h | Notificação |
| **Qualidade baixa** | score < 0.7 por 1h | Notificação + revisão |
| **Erros LLM** | taxa_erro > 10% por 15min | Notificação + fallback |
| **Cache miss alto** | hit_rate < 30% por 1dia | Revisão de TTL |

## 8. Retenção LGPD

| Período | Ação |
|---------|------|
| 0-90 dias | Dados completos (prompt, resposta, reasoning) |
| 90-180 dias | Anonimizados (prompt → [REDACTED], employee → hash) |
| 180+ dias | Eliminados |

```python
# observabilidade/compliance.py
def limpar_retidos(dias=90):
    """Remove dados além do período de retenção."""
    cutoff = timezone.now() - timedelta(days=dias)
    AgentTraceEvent.objects.filter(created_at__lt=cutoff).delete()
    CustoRecurso.objects.filter(created_at__lt=cutoff).delete()
```

## 9. Integração com React Loop

### Antes (sem observabilidade)

```python
# react_loop.py
def _agente(estado):
    modelo = construir_chat_model(estado["tenant_id"], tools=tools)
    resposta = modelo.invoke(list(estado["messages"]))
    self._registrar_uso(estado, resposta, duracao_ms)
    return {"messages": [resposta]}
```

### Depois (com observabilidade)

```python
# react_loop.py
def _agente(estado):
    modelo = construir_chat_model(estado["tenant_id"], tools=tools)
    resposta = modelo.invoke(list(estado["messages"]))

    # Extrair reasoning/thinking
    raciocinio = _extrair_raciocinio(resposta)

    self._registrar_uso(estado, resposta, duracao_ms, raciocinio=raciocinio)
    return {"messages": [resposta]}
```

## 10. Integração com RoteadorLLM

### Antes

```python
# roteador.py
def chamar(self, tenant_id, messages, max_tokens=4096):
    resp = httpx.post(url, headers=headers, json=body, timeout=60)
    dados = resp.json()
    return self._extrair_resposta(provider, dados)
```

### Depois

```python
# roteador.py
def chamar(self, tenant_id, messages, max_tokens=4096):
    callback = CallbackRoteador()
    callback.antes_da_chamada(tenant_id, messages, max_tokens)

    resp = httpx.post(url, headers=headers, json=body, timeout=60)
    dados = resp.json()
    resultado = self._extrair_resposta(provider, dados)

    callback.depois_da_chamada(tenant_id, resultado, duracao_ms)
    return resultado
```
