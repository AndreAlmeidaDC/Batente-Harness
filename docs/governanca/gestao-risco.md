# Gestão de Risco de IA

> Harness Base PME — Gestão de Risco do Sistema de Gestão de IA  
> Versão: 1.0 · Data: 11/11/2026  
> Parte do Sistema de Governança de IA — [Índice Geral →](../README.md)  
> Referência: ISO/IEC 42001 (6.1.2, 8.1) · PL 2338 Art. 8º

---

## 1. Visão Geral

A gestão de risco de IA identifica, avalia, trata e monitora riscos associados aos agentes de IA operados pelo Harness Base PME. Este documento é o referenciador central e deve ser lido em conjunto com:

- [`politica-ia.md`](politica-ia.md) — compromissos de uso responsável
- [`pl2338.md`](pl2338.md) — classificação de risco e avaliação de impacto
- [`iso42001.md`](iso42001.md) — controles do Anexo A
- [`lgpd.md`](lgpd.md) — proteção de dados pessoais

---

## 2. Processo de Gestão de Risco

O processo segue o ciclo da ISO 42001:

```
1. Identificação → 2. Análise/Avaliação → 3. Tratamento → 4. Monitoramento → 5. Revisão
```

### 2.1. Identificação de Riscos

Riscos são identificados a cada criação/edição de agente, a cada 6 meses (revisão periódica) e quando há incidente.

| Fonte de risco | Método de identificação |
|---------------|------------------------|
| Classificação do agente | `classificar_risco()` em `observabilidade/evals.py` |
| Evals automáticos | LLM-as-judge: consistência, relevância, segurança |
| Logs de erro | Sessões FAILED, erros de LLM (503, 429, 400, timeout) |
| Auditoria | `SecurityEvent` (gate rejeitado, violação de requisito) |
| Compliance | `compliance_diario` (anonimização, retenção) |

### 2.2. Classificação de Risco (PL 2338 Art. 8º)

```python
# observabilidade/evals.py
def classificar_risco(agente):
    """Classifica o risco de um agente."""
    score = 0
    if agente.gates_config.get("requirement"):
        score += 1          # Requer aprovação humana
    if agente.tool_allowlist:
        score += 1          # Tem allowlist de ferramentas
    if agente.modo == "executor":
        score += 2          # Modo executor (ação direta)
    if score >= 3:
        return "ALTO"
    if score >= 1:
        return "MÉDIO"
    return "BAIXO"
```

### 2.3. Matriz de Risco

| Probabilidade \ Impacto | BAIXO | MÉDIO | ALTO |
|------------------------|-------|-------|------|
| **BAIXO** | BAIXO | MÉDIO | ALTO |
| **MÉDIO** | MÉDIO | ALTO | CRÍTICO |
| **ALTO** | ALTO | CRÍTICO | CRÍTICO |

---

## 3. Registro de Riscos Identificados

| ID | Risco | Categoria | Probabilidade | Impacto | Nível | Controle | Status |
|----|-------|-----------|---------------|---------|-------|----------|--------|
| R-01 | Exposição de prompts no LLM | Privacidade | Média | Média | MÉDIO | Anonimização após 90d; aviso no input do chat | Implementado |
| R-02 | Decisão errada do agente | Segurança | Média | Alta | ALTO | Evals automáticos; supervisão humana para tools mutáveis | Implementado |
| R-03 | Vazamento entre tenants | Segurança | Baixa | Crítica | ALTO | Isolamento por tenant (`TenantGatekeeperMiddleware`); testes de isolamento | Implementado |
| R-04 | Custo excessivo | Operacional | Média | Baixa | MÉDIO | Limites por tenant; painel de custos | Implementado |
| R-05 | Violação de LGPD (dados pessoais) | Compliance | Média | Alta | ALTO | `LOG_CONTEUDO_CONVERSA=False` em produção; anonimização 90d | Implementado |
| R-06 | Falta de supervisão humana | Ética | Média | Alta | ALTO | Gates de aprovação; inbox de decisão | Implementado |
| R-07 | Viés algorítmico | Ética | Baixa | Média | MÉDIO | Evals de viés; alertas de score de segurança | Implementado |
| R-08 | Dependência de provedor externo | Operacional | Média | Média | MÉDIO | 17 provedores BYOK disponíveis; roteador com retry | Implementado |
| R-09 | Sandbox escape (ferramentas) | Segurança | Baixa | Crítica | ALTO | `SANDBOX_PROVIDER=docker` recusado em produção; provedor efêmero exigido | Implementado |
| R-10 | Falta de HSTS/CSP | Segurança | Média | Alta | ALTO | Adicionados em `_producao.py` (`SECURE_HSTS_PRELOAD`, `CSP`) | Corrigido |

---

## 4. Tratamento de Riscos

Para cada risco identificado, é aplicada uma das quatro estratégias:

| Estratégia | Descrição | Exemplo no Harness |
|------------|-----------|-------------------|
| **Mitigar** | Reduzir probabilidade ou impacto | Anonimização, evals, gates de aprovação |
| **Evitar** | Eliminar a causa do risco | Não coletar dados sensíveis; não usar sandbox docker em produção |
| **Transferir** | Repassar a responsabilidade | BYOK — tenant gerencia próprias chaves de API |
| **Aceitar** | Aceitar o risco residual | Riscos de baixo nível monitorados sem ação imediata |

---

## 5. Monitoramento Contínuo

| Mecanismo | Frequência | Onde fica |
|-----------|------------|-----------|
| Evals automáticos (LLM-as-judge) | Por execução | `observabilidade/evals.py` |
| Compliance diário (anonimização, retenção) | Diário | `observabilidade/tasks.py` (`compliance_diario`) |
| Painel de métricas e custos | Tempo real | `interface_no_code/views_painel.py` |
| Dashboard de auditoria | Sob demanda | `/auditoria/` |
| Logs de erro LLM | Tempo real | `runserver.log` + OpenTelemetry spans |
| Revisão de riscos | Semestral | Este documento (`gestao-risco.md`) |

---

## 6. Riscos Críticos — Plano de Ação

| ID | Risco | Ação de Tratamento | Responsável | Prazo |
|----|-------|-------------------|-------------|-------|
| R-03 | Vazamento entre tenants | Manter testes de isolamento verdes; revisar `_sessao_do_usuario()` | Time de Segurança | Contínuo |
| R-05 | Violação de LGPD | Garantir `LOG_CONTEUDO_CONVERSA=False` em produção; menu de direitos do titular | DPO / Compliance | Contínuo |
| R-10 | Falta de HSTS/CSP | Implementado (`SECURE_HSTS_PRELOAD=True`, `CSP` em `_producao.py`) | Time de Infra | Concluído |

---

## 7. Vinculação com Outros Documentos

| Risco | Documento vinculado | Seção |
|-------|-------------------|-------|
| R-01, R-05 | `lgpd.md` | Anonimização, retenção, direitos do titular |
| R-02, R-06, R-07 | `pl2338.md` | Classificação de risco, supervisão humana, não discriminação |
| R-03, R-09, R-10 | `iso42001.md` | Controles operacionais (A.8), segurança |
| Todos | `politica-ia.md` | Princípios de uso responsável |

---

## 8. Revisão e Atualização

Este documento é revisado:

- **Semestralmente** — revisão de riscos e controles
- **Após incidente** — atualização com lições aprendidas
- **Ao criar novo tipo de agente** — nova classificação de risco

---

*Documento mantido pelo time de governança. Alterações na classificação de risco devem ser refletidas em `observabilidade/evals.py` e nos testes de conformidade.*