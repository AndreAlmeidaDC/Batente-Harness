# Investigation — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 013-contexto-pleno-wildcard
**Data:** 2026-12-01
**Base:** `_reversa_forward/013-contexto-pleno-wildcard/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/investigation.md`

---

## 1. Estado atual do `EpochDBMultiTenantServer`

**Arquivo:** `rag/services/servidor_multitenant.py`

O wrapper atual:
- Cada tenant recebe uma instância física isolada em `<storage_dir>/tenants/<tenant_id>/`
- Isolamento por header `X-Tenant` + allowlist (`tenant_permitido` verifica `Tenant.objects.filter(pk=..., active_plan_status=ACTIVE)`)
- **Não suporta wildcard `*`/`all`**
- **Não suporta namespaces aninhados** (feature 014)
- Reutiliza `handle_route` do upstream sem abrir socket (`_Despachante`)

Rotas atuais do upstream (`epochdb/api/server.py` v1.14.2):
```
/remember, /remember_batch, /get, /update, /delete,
/query, /multi_hop, /get_timeline, /stats, /flush, /compact, /close
```

Parâmetros de `/query` (v1.14.2):
```python
text = req_data.get("text")
k = req_data.get("k", 5)
filters = req_data.get("filters")
min_score = req_data.get("min_score", 0.0)
```

O parâmetro `filters` pode conter `namespace` para filtrar por namespace específico. O wildcard `*`/`all` no EpochDB 1.14.2 permite agregação em `/entity_graph`, `/stats`, `/export`, `/skills`, `/entity_types`.

---

## 2. O que o EpochDB 1.14.2 oferece para wildcard

Do changelog upstream (0.14.0, 0.15.0):
- **Unified "All Namespaces" wildcard**: `*` e `all` agregam partições dentro de um tenant em `/entity_graph`, `/stats`, `/export`, `/skills`, `/entity_types`
- **Hierarchical Multi-Level Scoping**: namespaces aninhados com scoped API keys e `HTTP 403` para partições não autorizadas
- Wildcard preserva isolamento entre tenants (agregação só dentro do mesmo tenant)

---

## 3. Arquivos a modificar

| Arquivo | Alteração esperada |
|---------|-------------------|
| `rag/services/servidor_multitenant.py` | Aceitar `namespace=*` ou `namespace=all` no corpo da requisição ou query string; validar allowlist por tenant antes de agregar; retornar 403 se tentar cross-tenant |
| `rag/services/cliente_epochdb.py` | Permitir enviar `namespace=*` ou `namespace=all` nos metadados/filtros |
| `rag/services/backend_epochdb.py` | Repassar namespace wildcard para `EpochDB.query()` (já aceita `filters`) |
| `rag/tests/test_servidor_multitenant.py` | Adicionar testes de wildcard com isolamento por tenant |
| `rag/tests/test_isolamento_tenant.py` | Adicionar testes de cross-tenant com wildcard |

---

## 4. Padrão de namespaces/wildcard hoje (projeto Harness)

**Não existe wildcard.** O isolamento é 100% por diretório físico por tenant. O namespace é passado apenas nos metadados do corpo da requisição (pelo cliente).

Para implementar wildcard:
1. O cliente envia `namespace: "*"` ou `namespace: "all"` nos filtros/metadados
2. O servidor valida o tenant via `X-Tenant` + allowlist
3. O servidor passa o namespace wildcard para o EpochDB, que agrega dentro do tenant
4. O servidor garante que nenhum dado de outro tenant vaze

---

## 5. Impacto na Política de IA

A feature 013 **não altera o modelo `PoliticaIA` nem os guardrails**. O wildcard é decisão técnica de memória. No entanto, deve ser avaliado contra:

- **Seção LGPD**: `dados_sensiveis_externo_permitido`, `anonimizacao_obrigatoria` — se dados sensíveis puderem ser acessados via contexto pleno, a política deve refletir isso
- **Seção conformidade**: nível de risco PL 2338 — contexto pleno pode elevar o risco

---

## 6. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Vazamento de dados entre tenants via wildcard | Baixa | Crítico | Validação de allowlist por tenant antes de qualquer consulta com `*` |
| Agente não autorizado acessando contexto pleno | Média | Alto | Verificação de permissão no nível da aplicação |
| Consulta agregada impactando performance | Média | Médio | Respeitar `MAX_QUERY_K=50` |

---

Gerado por /reversa-plan em 2026-12-01