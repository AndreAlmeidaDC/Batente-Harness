# Compliance — LGPD + PL do Senado

> Conformidade do Harness Base PME com a Lei Geral de Protecao de Dados (LGPD) e o Projeto de Lei do Senado sobre IA (PL 2338/2023).

## 1. Visao Geral

| Legislacao | Escopo | Status |
|-----------|--------|--------|
| **LGPD** (Lei 13.709/2018) | Protecao de dados pessoais | Atendido |
| **PL 2338/2023** | Regulamentacao de IA | Atendido |

## 2. LGPD — Artigo por Artigo

### Art. 6o — Principios

| Principio | Como o Harness atende |
|-----------|----------------------|
| **Finalidade** | Logs de auditoria tem finalidade clara: seguranca, compliance, custo |
| **Adequacao** | Dados coletados sao adequados ao proposito (observabilidade LLM) |
| **Necessidade** | So coleta o necessario (prompt, resposta, reasoning, tokens) |
| **Livre acesso** | Tenant pode exportar seus dados a qualquer momento |
| **Qualidade** | Dados sao precisos e atualizados |
| **Transparencia** | Usuario e informado sobre coleta de dados |
| **Seguranca** | Tenant isolation + criptografia em transito |
| **Prevencao** | Evals automaticos detectam problemas antes de causarem dano |
| **Nao discriminacao** | Evals de vies detectam discriminacao |
| **Responsabilizacao** | Audit trail completo de cada decisao |

### Art. 7o — Base Legal

| Base legal | Quando se aplica |
|-----------|-----------------|
| **Legitimo interesse** (Art. 7o, IX) | Controle de custos, seguranca, auditoria |
| **Obrigacao legal** (Art. 7o, II) | Cumprimento do PL 2338/2023 (registro de decisoes IA) |

### Art. 11 — Dados Sensiveis

| Tipo de dado | Coletado? | Justificativa |
|-------------|-----------|---------------|
| Dados de saude | Nao | Nao aplicavel |
| Biometria | Nao | Nao aplicavel |
| Dados de menores | Nao | Nao aplicavel |
| Conviccoes religiosas | Nao | Nao aplicavel |

### Art. 15 — Eliminacao

```python
# observabilidade/compliance.py
def anonymizar_logs(tenant_id):
    """Anonimiza dados pessoais dos logs (Art. 15 LGPD)."""
    import hashlib

    for evento in AgentTraceEvent.objects.filter(
        session__employee__department__tenant_id=tenant_id
    ):
        detalhe = evento.detalhe or {}
        if "employee_id" in detalhe:
            detalhe["employee_id_hash"] = hashlib.sha256(
                detalhe["employee_id"].encode()
            ).hexdigest()[:16]
            del detalhe["employee_id"]
            evento.detalhe = detalhe
            evento.save(update_fields=["detalhe"])


def eliminar_dados(tenant_id):
    """Elimina todos os dados do tenant (Art. 15 LGPD)."""
    AgentTraceEvent.objects.filter(session__employee__department__tenant_id=tenant_id).delete()
    CustoRecurso.objects.filter(tenant_id=tenant_id).delete()
    SecurityEvent.objects.filter(tenant_id=tenant_id).delete()
```

### Art. 18 — Direitos do Titular

| Direito | Implementacao |
|---------|--------------|
| **Confirmacao** | Tenant pode consultar se seus dados sao processados |
| **Acesso** | Exportacao completa em JSON (Art. 18, II) |
| **Correcao** | Edicao via Django admin (Art. 18, III) |
| **Anonimizacao** | Funcao anonymizar_logs() (Art. 18, IV) |
| **Portabilidade** | Export formatado em JSON/CSV (Art. 18, V) |
| **Eliminacao** | Funcao eliminar_dados() (Art. 18, VI) |

```python
# observabilidade/compliance.py
def exportar_dados(tenant_id):
    """Exporta todos os dados do tenant (Art. 18 LGPD)."""
    return {
        "tenant_id": str(tenant_id),
        "trace_events": list(
            AgentTraceEvent.objects.filter(
                session__employee__department__tenant_id=tenant_id
            ).values("id", "turn", "tipo", "no", "detalhe", "custo", "created_at")
        ),
        "custos": list(
            CustoRecurso.objects.filter(tenant_id=tenant_id).values(
                "id",
                "momento",
                "recurso",
                "provedor",
                "modelo",
                "quantidade",
                "unidade",
                "custo",
                "created_at",
            )
        ),
        "security_events": list(
            SecurityEvent.objects.filter(tenant_id=tenant_id).values(
                "id", "tipo", "detalhe", "created_at"
            )
        ),
    }
```

### Art. 26 — Relatorio de Impacto (DPIA)

```python
# observabilidade/compliance.py
def gerar_dpia(tenant_id):
    """Gera Relatorio de Protecao de Dados (Art. 26 LGPD)."""
    return {
        "tenant_id": str(tenant_id),
        "data_geracao": timezone.now().isoformat(),
        "dados_coletados": [
            "Prompt de LLM (textos enviados ao modelo)",
            "Resposta do LLM (textos gerados pelo modelo)",
            "Reasoning/thinking do LLM (raciocinio interno)",
            "Tokens (quantidade, nao conteudo)",
            "Custo (valor em USD)",
            "Latencia (milissegundos)",
        ],
        "finalidade": "Observabilidade de decisoes IA, compliance, controle de custo",
        "base_legal": "Legitimo interesse (Art. 7o, IX) + Obrigacao legal (Art. 7o, II)",
        "medidas_seguranca": [
            "Tenant isolation (dados separados por empresa)",
            "Criptografia em transito (TLS)",
            "Acesso restrito (autenticacao + autorizacao)",
            "Audit trail imutavel",
        ],
        "retencoes": {
            "completa": "90 dias",
            "anonimizada": "180 dias",
            "eliminada": "apos 180 dias",
        },
        "risco": "BAIXO — dados de uso, nao dados sensiveis",
    }
```

### Art. 46 — Seguranca

| Medida | Implementacao |
|--------|--------------|
| **Criptografia** | TLS em transito (Phoenix self-host) |
| **Isolamento** | Tenant isolation em todas as queries |
| **Acesso** | Autenticacao Django + autorizacao por tenant |
| **Audit trail** | AgentTraceEvent imutavel |

## 3. PL do Senado — PL 2338/2023

### Art. 5o — Transparencia

| Requisito | Implementacao |
|-----------|--------------|
| **Informar uso de IA** | Badge "Decisao IA" no chat |
| **Explicar decisao** | Trace completo: prompt -> reasoning -> resposta |
| **Acesso ao trace** | Dashboard Phoenix com detalhes |

### Art. 6o — Explicabilidade

| Requisito | Implementacao |
|-----------|--------------|
| **Raciocinio do modelo** | AgentTraceEvent.detalhe.raciocinio captura reasoning/thinking |
| **Dados de entrada** | AgentTraceEvent.detalhe.prompt captura o prompt |
| **Dados de saida** | AgentTraceEvent.detalhe.resposta captura a resposta |
| **Fatores relevantes** | Tokens, modelo, provedor, latencia |

### Art. 7o — Supervisao Humana

| Requisito | Implementacao |
|-----------|--------------|
| **Aprovacao humana** | Gates de aprovacao no ReactLoop (ToolNode) |
| **Intervencao** | Pausa automatica para decisoes mutaveis |
| **Controle** | Usuario aprova/rejeita cada acao |

### Art. 8o — Avaliacao de Risco

| Requisito | Implementacao |
|-----------|--------------|
| **Classificacao de risco** | classificar_risco(agente) retorna BAIXO/MEDIO/ALTO |
| **Evals automaticos** | LLM-as-judge: consistencia, relevancia, seguranca |
| **Monitoramento continuo** | Alertas de degradacao de qualidade |

```python
# observabilidade/evals.py
def classificar_risco(agente):
    """Classifica o risco de um agente (PL 2338/2023)."""
    score = 0
    if agente.gates_config.get("requirement"):
        score += 1
    if agente.tool_allowlist:
        score += 1
    if agente.modo == "executor":
        score += 2
    if score >= 3:
        return "ALTO"
    if score >= 1:
        return "MEDIO"
    return "BAIXO"
```

### Art. 9o — Nao Discriminacao

| Requisito | Implementacao |
|-----------|--------------|
| **Deteccao de viés** | Evals de seguranca verificam respostas enviesadas |
| **Correcao automatica** | Alertas quando score de seguranca cai |

### Art. 10 — Registro

| Requisito | Implementacao |
|-----------|--------------|
| **Registro de decisoes** | Cada decisao LLM gera AgentTraceEvent |
| **Imutabilidade** | AgentTraceEvent nao pode ser editado |
| **Rastreabilidade** | Trace ID conecta evento -> custo -> seguranca |
| **Retencao** | 90 dias completos + 90 dias anonimizados |

## 4. O que e Logado

| Dado | Finalidade | Retencao |
|------|-----------|----------|
| Prompt enviado | Debug, compliance | 90 dias |
| Resposta do LLM | Debug, quality | 90 dias |
| Reasoning/thinking | Explicabilidade (PL 2338) | 90 dias |
| Tokens | Custo, metricas | 180 dias |
| Custo | Billing, orcamento | 180 dias |
| Latencia | Performance | 90 dias |
| employee_id | Auditoria | 90 dias (depois hash) |
| tenant_id | Isolamento | Nunca (chave de-partition) |
| Texto da conversa (INPUT/OUTPUT) | Diagnostico local — **apenas** com `LOG_CONTEUDO_CONVERSA=True` (dev) | **nao vai para log** em producao (so `chars=N`) |

## 5. O que NAO e Logado

| Dado | Por que |
|------|---------|
| Senhas | Nunca armazenadas |
| Chaves de API | So vault_ref (hash) |
| Dados de saude | Nao aplicavel |
| Biometria | Nao aplicavel |
| Dados de menores | Nao aplicavel |
| Texto da conversa em log (producao) | `LOG_CONTEUDO_CONVERSA=False` (default): log so metadados (chars, custo, status) |

## 6. Retencao e Anonimizacao

### Politica de Retencao

| Periodo | Acao | Dados |
|---------|------|-------|
| **0-90 dias** | Dados completos | Prompt, resposta, reasoning, tokens, custo |
| **90-180 dias** | Anonimizados | prompt -> [DADOS PESSOAIS REMOVIDOS], employee -> hash |
| **180+ dias** | Eliminados | Todos os dados removidos |
| **0-180 dias** | IOs de sessao (conversa integral) | Tabela `session_io` de `limpar_retidos` — eliminada no prazo operacional (item 32) |

### Execucao Automatica

```python
# Celery task (diaria)
@app.task
def executar_retencao():
    """Executa retencao de dados conforme politica LGPD."""
    from observabilidade.compliance import limpar_retidos, anonymizar_90_dias

    anonymizar_90_dias()
    limpar_retidos(dias=180)
```

## 7. Direitos do Titular

### Exportacao (Art. 18, II)

```python
# API endpoint: GET /api/compliance/exportar/
def exportar(request, tenant_id):
    dados = exportar_dados(tenant_id)
    return JsonResponse(dados, json_dumps_params={"ensure_ascii": False})
```

### Correcao (Art. 18, III)

Django admin permite edicao de dados pessoais.

### Eliminacao (Art. 18, VI)

```python
# API endpoint: POST /api/compliance/eliminar/
def eliminar(request, tenant_id):
    eliminar_dados(tenant_id)
    return JsonResponse({"status": "dados eliminados"})
```

### Portabilidade (Art. 18, V)

```python
# API endpoint: GET /api/compliance/portabilidade/
def portabilidade(request, tenant_id):
    dados = exportar_dados(tenant_id)
    return JsonResponse(dados, json_dumps_params={"ensure_ascii": False})
```

## 8. DPIA (Data Protection Impact Assessment)

### O que e

Relatorio obrigatorio (Art. 26 LGPD) que documenta quais dados sao processados, por que, como sao protegidos, quais riscos existem e como sao mitigados.

### Quando gerar

- A cada 6 meses (automatico)
- Quando houver mudanca significativa no processamento
- Quando solicitado pela ANPD

## 9. Auditoria

### SecurityEvent (eventos imutaveis)

| Evento | Quando |
|--------|--------|
| `llm_chamada` | Cada chamada de LLM |
| `gate_aprovado` | Gate de aprovacao aprovado |
| `gate_rejeitado` | Gate de aprovacao rejeitado |
| `violacao_requisito` | Violacao de requisito detectada |
| `cache_hit` | Resposta veio do cache |
| `erro_llm` | Erro na chamada de LLM |

### Consultas para Auditor

```python
# Todas as decisoes de um tenant
AgentTraceEvent.objects.filter(
    session__employee__department__tenant_id=tenant_id, tipo="llm"
).order_by("-created_at")

# Violacoes de requisitos
AgentTraceEvent.objects.filter(tipo="verificacao", session__requirement_violations__gt=0)

# Custo por modelo
CustoRecurso.objects.filter(tenant_id=tenant_id, recurso="llm").values("modelo").annotate(
    total=Sum("custo")
)
```
