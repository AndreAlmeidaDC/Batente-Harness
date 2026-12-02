# Cápsula de reprodução

- **Commit base:** `655f7bf`
- **Branch:** `main`
- **Ambiente:** Linux, Python 3.13, Django dev, PostgreSQL do Compose
  (`DATABASE_URL=postgresql://harness:***@172.21.0.5:5432/harness_base_pme`)
- **Data:** 2026-12-02

## Comandos

```bash
grep -rn "delegar_tarefa" --include=*.py . | grep -v "/tests/"
# apenas a definição em a2a_hub/services/bridge.py:127

.venv/bin/python -m pytest a2a_hub/tests/ -q
# 52 passed (o serviço está testado isoladamente)

grep -rn "a2a" ferramentas/*.py
# nenhum resultado: nenhuma tool A2A no ToolBus
```

## Resultado

- Taxa: 100% (determinístico)
- Classificação: determinístico
- Prova: o runtime nunca chama `delegar_tarefa`; o LLM não recebe a lista
  de agentes A2A; nenhum `A2aDelegationLog` é criado pela delegação.
