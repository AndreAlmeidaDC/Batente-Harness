# Pente fino — 2026-11-29

> Contexto: `pente-fino-qualidade`
> Modo: `gated` com autorização explícita do usuário para aplicar as correções
> Escopo: hotpaths de chat, memória agêntica, guardrails de política de IA,
> compliance/retenção, dashboard, sandbox de ferramentas e plugins nativos.

## Método

1. Leitura dos hotpaths e dos gates existentes (`docs/standards/`, CI).
2. Verificação de comportamento com testes focados, em banco Postgres isolado
   (`127.0.0.1:5433`) e `EPOCHDB_STORAGE_DIR` em `/tmp/opencode`.
3. Correção com teste de regressão; cada achado virou um `bug.md` neste contexto.
4. Medição antes/depois das otimizações em `_reversa_refactor/`.

## Achados corrigidos

| ID | Severidade | Resumo |
|----|------------|--------|
| BUG-20261129-FK5T | critical | Namespace de memória colidia entre departamentos do mesmo tenant |
| BUG-20261129-6YCR | medium | Supersede gravava vínculo invertido; camada semântica usava namespace divergente |
| BUG-20261129-AAOW | high | `verificar_tool` liberava tool sem categoria declarada |
| BUG-20261129-QXNF | medium | `verificar_plugin` estourava `ValueError` com classificação desconhecida |
| BUG-20261129-JZJV | medium | Testes de isolamento e gate de política quebrados no main |
| BUG-20261129-3RQS | low | Anexo de chat vazava arquivo temporário quando a leitura falhava |
| BUG-20261129-UXMH | medium | Confiança malformada derrubava toda a injeção de memória |

## Otimizações aplicadas

| ID | Ganho |
|----|-------|
| OPP-20261129-5M7V | Dashboard: 7×N aggregates → 1 agregação |
| OPP-20261129-647Y | Gate de política: 1 consulta por instância (cache) |
| OPP-20261129-VSGK | Compliance: N `save()` → `bulk_update` em lotes |
| OPP-20261129-EXGI | Cleaner: `COUNT(*)` por coluna → 1 por tabela |
| OPP-20261129-IAMA | Injeção de memória: dedupe morto removido |

## Verificações que passaram

- `ruff check .` limpo.
- `ruff format --check` limpo nos arquivos tocados.
- `manage.py check` sem issues.
- `scripts/validate_traceability.py` válido (706 arquivos).
- `scripts/lint_ratchet.py`: 225 achados vs baseline 236 (dívida caiu).
- Testes focados: `memoria_agentica/tests`, `test_politica_guardrails.py`,
  `test_dashboard_agregacao.py`, `test_home_ux.py`, `test_interface_flow.py`,
  `test_shell_ux.py`, `test_chat_estados_ui.py`, `test_compliance.py`,
  `test_cleaner.py` — verdes.

## Limitação de ambiente

`ferramentas/tests/test_caminhos_tenant.py`, `test_resolver_caminho.py`,
`test_toctou.py` e `test_session_artifacts_seguranca.py` falham nesta máquina
porque `data/sandbox` pertence ao uid 999 (usuário `harness` do container) com
modo 755; o usuário de host (uid 1000) não consegue criar
`data/sandbox/<tenant>/<department>`. Não é regressão de código: o resolver
falha fechado. Para rodar localmente, execute dentro do container ou ajuste a
permissão do bind mount.

## Dívidas registradas (não corrigidas nesta sessão)

- `verificar_mcp` aceita `categoria=None` e não tem chamador em produção;
  revisar quando o MCP passar a usar o guardrail.
- `armazenar_nota` aceita `metadados` arbitrários; validar o schema na escrita
  para não depender só do fallback de leitura.
- CI não pegou os testes quebrados de memória; conferir o escopo do job `test`
  e o `DATABASE_URL` do workflow.
