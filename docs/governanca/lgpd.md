# LGPD — Lei Geral de Proteção de Dados (Lei 13.709/2018)

> Harness Base PME — Conformidade com a LGPD  
> Versão: 1.0 · Data: 11/11/2026  
> Parte do Sistema de Governança de IA — [Índice Geral →](../README.md)

---

## 1. Visão Geral

O Harness Base PME atua como **operador e controlador de dados pessoais** no contexto de observabilidade de decisões de IA. Esta documentação descreve como a plataforma atende aos princípios e direitos da LGPD, com foco nos **direitos do titular (Art. 18)** e na **eliminação/anonimização (Art. 15 e Art. 18, IV)**.

---

## 2. Princípios LGPD (Art. 6º)

| Princípio | Como o Harness atende | Evidência |
|-----------|----------------------|-----------|
| **Finalidade** | Logs de auditoria têm finalidade clara: segurança, compliance, custo | `observabilidade/compliance.py` |
| **Adequação** | Dados coletados são adequados ao propósito (observabilidade LLM) | `observabilidade/evals.py` |
| **Necessidade** | Só coleta o necessário (prompt, resposta, reasoning, tokens, custo) | `observabilidade/compliance.py` — seção "O que é Logado" |
| **Livre acesso** | Tenant pode exportar seus dados a qualquer momento | Endpoint `exportar_dados()` |
| **Qualidade** | Dados precisos e atualizados | Dados imutáveis após criação (audit trail) |
| **Transparência** | Usuário é informado sobre coleta de dados | Tela de chat informa "IA ainda não está conectada" quando sem LLM; DPIA disponível |
| **Segurança** | Isolamento de tenant + criptografia em trânsito | `multi_tenant` + TLS (HSTS, CSP) |
| **Prevenção** | Evals automáticos detectam problemas antes de causarem dano | `observabilidade/evals.py` |
| **Não discriminação** | Evals de viés detectam discriminação | `observabilidade/evals.py` |
| **Responsabilização** | Audit trail completo de cada decisão | `AgentTraceEvent` imutável |

---

## 3. Anonimização — Pergunta Esclarecida

**Pergunta:** A anonimização serve para não enviar dados sensíveis e pessoais ao LLM?

**Resposta:** Sim. A anonimização no Harness Base PME tem dois propósitos distintos e complementares:

### 3.1. Anonimização de logs após processamento (pós-LLM)

Após o LLM processar os dados, os registros de auditoria (`AgentTraceEvent`) podem conter dados pessoais (prompt do usuário, resposta do modelo). A função `anonymizar_logs()` é executada após 90 dias e:

- Transforma `employee_id` em hash irreversível (SHA-256 truncado a 16 chars)
- Remove ou mascara prompts que contenham CPF em claro
- Substitui conteúdo sensível por `"[DADOS PESSOAIS REMOVIDOS]"`

Isso garante que, após o prazo operacional, os logs de auditoria não contenham mais dados pessoais identificáveis.

### 3.2. Não envio de dados sensíveis ao LLM

A plataforma **não filtra automaticamente** o que o usuário digita no chat antes de enviar ao LLM. A responsabilidade de não enviar dados sensíveis (CPF, dados de saúde, biometria, dados de menores, convicções religiosas) ao LLM é do **tenant/usuário**. O DPIA (Art. 26 LGPD) lista explicitamente que dados sensíveis não são coletados pela plataforma por design, mas se o usuário os incluir no prompt, eles serão processados pelo LLM e depois anonimizados nos logs após 90 dias.

**Recomendação:** Incluir aviso no input do chat informando que o usuário não deve compartilhar dados sensíveis pessoais.

---

## 4. Direitos do Titular (Art. 18)

O Harness implementa um **menu de acesso do titular** com as seguintes funcionalidades:

| Direito | Art. LGPD | Funcionalidade | Caminho/UI | Implementação |
|---------|-----------|----------------|------------|-------------|
| **Confirmação** | Art. 18, I | Verificar se dados são processados | Menu LGPD → "Confirmar tratamento" | `exportar_dados()` retorna se há registros |
| **Acesso** | Art. 18, II | Exportar todos os dados do titular | Menu LGPD → "Exportar meus dados" | `exportar_dados()` → JSON completo |
| **Correção** | Art. 18, III | Solicitar correção de dados pessoais | Menu LGPD → "Corrigir dados" | Django admin + solicitação via ticket |
| **Anonimização** | Art. 18, IV | Anonimizar dados pessoais | Automático (após 90 dias) | `anonymizar_logs()` |
| **Portabilidade** | Art. 18, V | Exportar em formato portável | Menu LGPD → "Portabilidade" | `exportar_dados()` → JSON/CSV |
| **Eliminação** | Art. 18, VI | Eliminar todos os dados | Menu LGPD → "Eliminar meus dados" | `eliminar_dados()` |

### 4.1. Fluxo de Eliminação (Art. 15 e Art. 18, VI)

```python
# observabilidade/compliance.py
def eliminar_dados(tenant_id: str) -> None:
    """Elimina todos os dados do tenant (Art. 15 LGPD)."""
    AgentTraceEvent.objects.filter(
        session__employee__department__tenant_id=tenant_id
    ).delete()
    CustoRecurso.objects.filter(tenant_id=tenant_id).delete()
    SecurityEvent.objects.filter(tenant_id=tenant_id).delete()
```

A eliminação é **irreversível** e escopada por tenant (T181: nunca apaga dados de outro tenant).

---

## 5. Base Legal (Art. 7º)

| Base legal | Quando se aplica |
|-----------|-----------------|
| **Legítimo interesse** (Art. 7º, IX) | Controle de custos, segurança, auditoria |
| **Obrigação legal** (Art. 7º, II) | Cumprimento do PL 2338/2023 (registro de decisões IA) |

---

## 6. Dados Sensíveis (Art. 11)

| Tipo de dado | Coletado pela plataforma? | Justificativa |
|-------------|---------------------------|---------------|
| Dados de saúde | Não | Não aplicável ao escopo |
| Dados biométricos | Não | Não aplicável |
| Dados de menores | Não | Não aplicável |
| Convicções religiosas | Não | Não aplicável |
| Dados genéticos | Não | Não aplicável |

**Aviso:** Se o usuário incluir tais dados no prompt do chat, eles serão processados pelo LLM (conforme configuração do provedor) e posteriormente anonimizados nos logs após 90 dias.

---

## 7. Retenção e Anonimização

| Período | Ação | Dados |
|---------|------|-------|
| **0-90 dias** | Dados completos | Prompt, resposta, reasoning, tokens, custo |
| **90-180 dias** | Anonimizados | prompt → `[DADOS PESSOAIS REMOVIDOS]`, employee → hash |
| **180+ dias** | Eliminados | Todos os dados removidos |

Execução automática via Celery (`compliance_diario`, agendado em `CELERY_BEAT_SCHEDULE`).

---

## 8. DPIA (Art. 26)

O Relatório de Impacto à Proteção de Dados é gerado automaticamente a cada 6 meses via `gerar_dpia(tenant_id)` e documenta: dados coletados, finalidade, base legal, medidas de segurança, riscos identificados e retenção.

---

## 9. O que é Logado vs O que Não é Logado

| Dado | Logado em produção? | Motivo |
|------|---------------------|--------|
| Prompt do usuário | Não (apenas metadados: chars) | `LOG_CONTEUDO_CONVERSA=False` default |
| Resposta do LLM | Não (apenas metadados) | `LOG_CONTEUDO_CONVERSA=False` default |
| Tokens | Sim | Custo e métricas |
| Custo | Sim | Billing e orçamento |
| Latência | Sim | Performance |
| `employee_id` | Sim (90 dias), depois hash | Auditoria e anonimização |
| Senhas | Nunca | Nunca armazenadas |
| Chaves de API | Não (apenas vault_ref) | Referência ao cofre de segredos |

---

*Documento mantido pelo time de compliance. Alterações na política de retenção devem ser refletidas em `observabilidade/compliance.py` e nas configurações de `OBSERVABILIDADE_RETENCAO_*_DIAS`.*