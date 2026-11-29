# Inspeção completa — auditoria por app

> Contexto: `auditoria-completa`
> Data: 2026-11-29
> Método: leitura dos hotpaths, varredura de padrões de risco (`except Exception: pass`, `TODO`, `FIXME`, god files >800 linhas, funções >80 linhas) e confirmação de chamadores onde possível.
> Limite: registro dinâmico do Django (urls, signals, apps, registry) impede afirmar código morto com 100% de certeza sem execução; suspeitas são marcadas como "a confirmar".

## Resumo por app

| App | Status | Principais achados |
|-----|--------|--------------------|
| `ferramentas/` | 🟡 funcional, limitação de ambiente | Sandbox por tenant/department implementada (T135). Limitação: `data/sandbox` do bind mount pertence a uid 999 no container; no host (uid 1000) não é gravável. Corrigido com `SANDBOX_BASE` configurável + testes isolados em `tmp_path`. |
| `memoria_agentica/` | 🟢 corrigido no pente-fino | 7 bugs corrigidos (namespace, supersede, guardrails, confiança malformada, testes quebrados, temp file). Cache de gate e dedupe morto otimizados. |
| `agente_runtime/` | 🟢 corrigido no pente-fino | `verificar_tool`/`verificar_plugin` fail-closed. `react_loop_helpers` descarta memória inteira em exceção (mitigado pela robustez de confiança). |
| `interface_no_code/` | 🟢 corrigido no pente-fino | Dashboard 1 agregação; chat temp-file em `finally`; download de artefato seguro. |
| `observabilidade/` | 🟢 otimizado no pente-fino | `anonimizar_logs` `bulk_update` lotes de 500. |
| `plugin/nativos/data_scientist/` | 🟢 otimizado no pente-fino | `_detectar_nulos` 1 `COUNT(*)` por tabela. |
| `permissoes/` | 🟡 funcional | Sandbox Docker endurecida (T136), fail-closed sem fallback local. Ciclo de vida via beat `limpar_sandboxes_orfas`. |
| `billing_byok/` | 🟡 funcional | 17 provedores BYOK + 3 de plataforma, roteador, vault. |
| `multi_tenant/` | 🟡 funcional | Tenant/Department/Employee, papéis derivados. |
| `mcp_hub/` / `a2a_hub/` | 🟡 funcional | Presets, bridges. |
| `contexto/` / `memoria/` | 🟡 funcional | Pipeline e compactação de contexto, memória de sessão. |
| `rag/` | 🟡 funcional | EpochDB embarcado (chromadb+pgvector+Neo4j removidos). |
| `auditoria/` / `super_admin/` / `verificacao/` | 🟡 funcional | Dashboard LGPD/PL2338, superadmin, verificadores. |
| `analise/` / `anonimizacao/` / `a2a/` | ⚪ não avaliado profundamente | Fora do escopo do pente-fino; candidatos a inspeção dedicada. |

## Dívida crítica — sandbox de arquivos (ambiente + código)

**SANDBOX-001 (médio)** — `data/sandbox` não gravável no host de desenvolvimento.
- Causa: bind mount `./data:/app/data:z` herda dono/permissão do host; no container o app roda como `harness` (uid 999) e o `init-data` faz `chown -R harness:harness /app/data/sandbox`. No host, o usuário (uid 1000) não grava em `data/sandbox/` (modo 755, uid 999).
- Impacto: testes de gravação em sandbox falham no host; em produção funciona (container).
- Correção aplicada: `SANDBOX_BASE` configurável em `harness_base_pme/settings/base.py` (padrão `BASE_DIR/data/sandbox`); `ferramentas/caminhos.py::_base_sandbox()` lê a settings; testes isolam em `tmp_path`. Mesmo tratamento para o diretório de locks (`LOCK_DIR`, `ferramentas/services/file_lock.py::_obter_diretorio_lock`).
- Dívida residual: falta smoke de integração que rode `init-data` com volume montado e verifique uid/gid 999 em `sandbox/locks`. Além disso, 3 testes de sandbox/locks quebram no host por problemas nos próprios testes (pré-existentes, não regressão de produção): `test_resolver_caminho_symlink_raiz_bloqueado`, `test_toctou.py::test_limpar_locks_estaleiros`, `test_toctou.py::test_hash_antes_diferente_deteta_toctou`.

**SANDBOX-002 (baixo)** — `test_resolver_caminho.py` e `test_toctou.py` passam string `"tenant-a"` em campo `tenant_id` (UUID).
- Impacto: esses testes quebram independentemente de mudanças de código (pré-existente).
- Correção sugerida: gerar `uuid.uuid4()` nos testes.

## Código morto suspeito (a confirmar)

- `verificar_mcp` em `agente_runtime/grafo/politica_guardrails.py`: aceita `categoria=None` (mesmo padrão fail-open de `verificar_tool` antes da correção) e não tem chamador em produção. Registrado como dívida separada.
- `agente_runtime/ferramentas.py:montar_tools` e registros de tool: possível overlap com `ferramentas/tools_builtin.py` e `mcp_hub/presets/`. Não confirmado como duplicação.
- Módulos em `memoria_agentica/benchmarks/`: `personamem.py`, `longmem.py`, `locomo.py` geram queries de avaliação; verificar se são chamados em produção ou só em testes offline.

## God files / funções longas (candidatos a refatoração)

- `agente_runtime/grafo/react_loop_helpers.py`: >800 linhas, concentra memória, tools, guardrails e montagem de prompt.
- `interface_no_code/views/dashboard.py`: já refatorado (`_coletar_tokens_por_dia` extraído).
- `observabilidade/compliance.py`: `limpar_retidos` abrange 7 tabelas; candidato a divisão por tabela.

## Otimizações já aplicadas (pente-fino)

| ID | App | Ganho |
|----|-----|-------|
| OPP-20261129-5M7V | interface_no_code | Dashboard: 7×N aggregates → 1 agregação |
| OPP-20261129-647Y | memoria_agentica | Gate de política: 1 consulta por instância (cache) |
| OPP-20261129-VSGK | observabilidade | Compliance: N `save()` → `bulk_update` lotes 500 |
| OPP-20261129-EXGI | plugin/data_scientist | Cleaner: `COUNT(*)` por coluna → 1 por tabela |
| OPP-20261129-IAMA | memoria_agentica | Injeção: dedupe morto por prefixo removido |

## Bugs já corrigidos (pente-fino)

7 bugs em `_reversa_bugs/pente-fino-qualidade/bugs/` (FK5T, 6YCR, AAOW, QXNF, JZJV, 3RQS, UXMH).

## Conclusão sobre liberação para uso público

Não recomendado liberar para uso público nesta versão sem:
1. Smoke de integração da sandbox (`init-data` + volume + uid 999) — valida a correção operacional em container real.
2. Confirmação de que `test_resolver_caminho.py`/`test_toctou.py` (bug de UUID nos testes) não mascaram regressão de código.
3. Inspeção dedicada a `analise/`, `anonimizacao/`, `a2a/` (fora do escopo deste pente-fino).
4. Execução da suíte completa (não apenas o escopo focado) com o banco de CI.

Os gates de código estão verdes (`ruff check`, `ruff format`, `manage.py check`, traceability 706, ratchet 225<236).
