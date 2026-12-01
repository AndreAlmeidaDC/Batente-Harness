# Investigation — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 014-isolamento-departamento-namespaces
**Data:** 2026-12-01
**Base:** `_reversa_forward/014-isolamento-departamento-namespaces/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/investigation.md`

---

## 1. Estado atual do `EpochDBMultiTenantServer` e `RegistroEpochDB`

**Arquivo:** `rag/services/servidor_multitenant.py`

O `RegistroEpochDB` atualmente:
- Cria uma instância `EpochDB` por tenant em `<storage_dir>/tenants/<tenant_id>/`
- Usa `threading.Lock` por tenant para serializar criação e purge
- O construtor `criar_instancia_epochdb` chama `EpochDB(storage_dir, tenant=tenant_id, namespace=namespace, ...)`

O `namespace` é passado como string simples para o construtor do EpochDB. Não há suporte a caminhos hierárquicos (`tenant/departamento/setor`).

---

## 2. O que o EpochDB 1.14.2 oferece para namespaces aninhados

Do changelog upstream (0.15.0):
- **Hierarchical Multi-Level Scoping**: namespaces aninhados arbitrários (`tenant/dealer-group/dealer/store`)
- **Scoped API keys**: restringidas a folhas exatas ou sub-árvores (`group_WELLER/*`), com `HTTP 403` para partições não autorizadas
- Wildcard e aninhamento preservam isolamento entre tenants

---

## 3. Arquivos a modificar

| Arquivo | Alteração esperada |
|---------|-------------------|
| `rag/services/servidor_multitenant.py` | `RegistroEpochDB.obter()` aceita caminho aninhado; `criar_instancia_epochdb()` passa namespace hierárquico para `EpochDB`; validação de caminho contra o tenant |
| `rag/services/cliente_epochdb.py` | Permitir namespace aninhado nos filtros/metadados |
| `rag/tests/test_isolamento.py` | Adicionar testes de isolamento por departamento com namespaces aninhados |
| `rag/tests/test_servidor_multitenant.py` | Adicionar testes de caminho aninhado e scoped API keys |

---

## 4. Padrão de namespaces hoje (projeto Harness)

O namespace atual é uma string simples (ex: `empresa`, `departamento:123`, `agente:456`). Não há caminhos hierárquicos com `/`.

Para implementar namespaces aninhados:
1. O cliente envia `namespace: "tenant/departamento/comercial"` nos filtros/metadados
2. O servidor valida que o caminho pertence ao tenant (prefixo do caminho deve ser o ID do tenant)
3. O servidor passa o namespace aninhado para o `EpochDB` construtor
4. O EpochDB 1.14.2 cria/acessa o sub-namespace dentro do tenant

---

## 5. Impacto na Política de IA

A feature 014 **não altera o modelo `PoliticaIA` nem os guardrails**. Namespaces aninhados são decisão técnica de memória. No entanto, deve ser avaliado contra:

- **Seção conformidade**: nível de risco PL 2338 — isolamento por departamento pode reduzir o risco de vazamento de dados sensíveis
- **Seção LGPD**: `anonimizacao_obrigatoria` — dados sensíveis de um departamento não devem ser acessíveis por outro

---

## 6. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Vazamento de dados entre departamentos via namespace aninhado | Baixa | Crítico | Validação de caminho de namespace contra o tenant antes de qualquer consulta |
| Agente acessando departamento não autorizado | Média | Alto | Scoped API key verificada no nível da aplicação |
| Caminho de namespace malformado | Média | Médio | Validação de formato do caminho antes de passar ao EpochDB |

---

Gerado por /reversa-plan em 2026-12-01