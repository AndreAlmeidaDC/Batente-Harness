# Bug — CustoRecurso não importado no dashboard (erro 500)

**ID canônico:** BUG-20261201-A1B2-custo-recurso-nao-importado  
**Display number:** 1  
**Data:** 2026-12-01  
**Status:** open  
**Phase:** triaging  
**Contexto:** atualizacao-epochdb  
**Área:** plataforma  
**Módulo:** interface_no_code  
**Feature:** 012-atualizacao-epochdb  

---

## 1. Descrição

O dashboard/home do Harness Base PME responde com erro 500 (Internal Server Error) quando acessado por usuário autenticado. O erro ocorre na view `home` de `interface_no_code/views/dashboard.py` porque o modelo `CustoRecurso` é usado na linha 226 mas não está importado no escopo do módulo.

**Mensagem de erro:**
```
UnboundLocalError: cannot access local variable 'CustoRecurso' where it is not associated with a value
```

**Stack trace:**
```
File "/app/interface_no_code/views/dashboard.py", line 226, in home
    CustoRecurso.objects.filter(tenant=tenant, created_at__gte=mes_atual).aggregate(
UnboundLocalError: cannot access local variable 'CustoRecurso' where it is not associated with a value
```

**Impacto:** Usuários não conseguem acessar o dashboard principal após o deploy da nova imagem.

---

## 2. Traceability (rastreabilidade)

**Specs que definem o comportamento esperado:**
- `_reversa_sdd/prd.md` — PRD geral do Harness Base PME (dashboard deve carregar sem erro)
- `_reversa_forward/012-atualizacao-epochdb/requirements.md` — RF-01 a RF-14 (atualização EpochDB)
- `_reversa_forward/012-atualizacao-epochdb/roadmap.md` — F8 (validar isolamento, LGPD e CI)

**Código afetado:**
- `interface_no_code/views/dashboard.py` — linha 226, view `home`

**Testes existentes relacionados:**
- Nenhum teste específico cobre a view `home` do dashboard com `CustoRecurso`.

---

## 3. Causa raiz

O modelo `CustoRecurso` é importado apenas dentro da função `_coletar_tokens_por_dia` (linha 42 do mesmo arquivo), como importação local:
```python
from agente_runtime.models import CustoRecurso
```

A view `home` (linha 226) usa `CustoRecurso.objects.filter(...)` mas o nome `CustoRecurso` não está definido no escopo do módulo, apenas no escopo local da função `_coletar_tokens_por_dia`.

---

## 4. Correção aplicada

**Arquivo alterado:** `interface_no_code/views/dashboard.py`

**Mudança:** Adicionar `CustoRecurso` à importação existente:
```python
# Antes:
from agente_runtime.models import AgentSession, AgentTemplate, SessionStep

# Depois:
from agente_runtime.models import AgentSession, AgentTemplate, SessionStep, CustoRecurso
```

**Commit:** `18da383`  
**Push:** `origin/fix/stack-epochdb-artefatos`  
**Build:** Imagem `harness-base-pme:latest` reconstruída com a correção  
**Deploy:** Serviços `app`, `celery`, `celery-beat` reiniciados com a nova imagem  
**Healthcheck:** `GET /health/` → 200 OK  
**Dashboard:** `GET /` → 302 (redirect para login, comportamento esperado para usuário não autenticado), sem erro 500

---

## 5. Testes de regressão

Não existem testes de unidade para a view `home` do dashboard. Recomenda-se adicionar teste que verifique que a view carrega sem erro 500 para usuário autenticado.

---

## 6. Relações

- `caused-by`: Nenhuma (erro de importação esquecido)
- `related-to`: Nenhuma

---

**Severidade:** HIGH (erro 500 em página principal, afeta todos os usuários autenticados)  
**Prioridade:** P0 (bloqueador de uso)  
**Visibility:** pública  
**Security suspected:** false  
**Spec gap:** false (dashboard home já existe no legado, o bug é regressão de importação)

---