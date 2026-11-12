# Plugins Nativos

Plugins embarcados com o Harness Base PME. Estes plugins vêm pré-instalados e podem ser ativados por qualquer tenant.

## Plugins Disponíveis

| Plugin | Versão | Descrição | Status |
|--------|--------|-----------|--------|
| data-scientist | 1.0.0 | Motor analítico avançado (DuckDB, LGPD, sandbox) | ✅ Estável |

## Plugin: data-scientist

### Capacidades

- **Ingestão de dados**: CSV, Parquet, JSON → DuckDB
- **Profiling**: Score de qualidade 0-100, detecção automática de PII
- **Limpeza**: Deduplicação, conversão de tipos (BR/US), tratamento de nulos
- **Anonimização LGPD**: CPF → `***.***.***-XX`, email → hash SHA-256
- **Resumo para LLM**: Gera texto descritivo para o agente
- **Sandbox**: Execução isolada de código Python (Docker/Firecracker)

### Tools

| Tool | Descrição |
|------|-----------|
| `ingestir_dados` | Importa CSV/Parquet/JSON para DuckDB |
| `perfilar_dados` | Analisa qualidade dos dados |
| `limpar_dados` | Remove duplicatas, converte tipos, trata nulos |
| `anonimizar_dados` | Mascara PII conforme LGPD |
| `preparar_dados` | Gera resumo natural para LLM |
| `executar_codigo_sandbox` | Executa Python em sandbox isolado |

### Análises Disponíveis

- Previsão de vendas (regressão, séries temporais)
- Análise de churn (taxa de saída, fatores de risco)
- Segmentação de clientes (K-Means, DBSCAN)
- Análise financeira (margem, fluxo de caixa, ROI)

### Ativação

```python
from plugin.services.plugin_registry import plugin_registry

# Ativar para o tenant
plugin_registry.activate_plugin("data-scientist", tenant_id=1)

# O agente agora tem acesso às tools
# montar_tools() automaticamente inclui as tools do plugin
```

### Testes

```bash
cd plugin/nativos/data_scientist
python -m pytest tests/ -v
# 115 testes passando
```

## Como Criar um Plugin Nativo

### 1. Estrutura mínima

```
plugin/nativos/meu_plugin/
├── __init__.py
├── manifest.json
├── SKILL.md
└── tools/
    ├── __init__.py
    └── minha_tool.py
```

### 2. manifest.json

```json
{
  "name": "meu-plugin",
  "version": "1.0.0",
  "description": "Descrição do plugin",
  "components": {
    "skills": ["minha-skill"],
    "tools": ["minha_tool"]
  }
}
```

### 3. Tool Python

```python
# plugin/nativos/meu_plugin/tools/minha_tool.py


def minha_tool(parametro: str, limite: int = 10) -> dict:
    """Descrição da tool para o LLM.

    Args:
        parametro: Descrição do parâmetro
        limite: Limite padrão

    Returns:
        Dict com resultado
    """
    # Sua lógica aqui
    return {
        "sucesso": True,
        "resultado": f"Processado: {parametro}",
    }
```

### 4. SKILL.md

```markdown
---
name: minha-skill
description: Descrição para o agente
tools:
  - minha_tool
---

# Minha Skill

Instruções para o agente usar esta skill.
```

### 5. Testes

```bash
cd plugin/nativos/meu_plugin
python -m pytest tests/ -v
```

## Convenções

- **Nome do diretório**: snake_case (ex: `data_scientist`)
- **Nome no manifest**: kebab-case (ex: `data-scientist`)
- **Tools**: função Python com docstring (descrição para o LLM)
- **Schema**: inferido dos type hints ou declarado no manifest
- **Testes**: isolados do Django (pytest.ini próprio)

## Segurança e Governança (LGPD)

- **Anonimização LGPD**: CPF → `***.***.***-XX`, email → hash SHA-256
- **Detecção automática de PII**: profiling identifica dados pessoais
- **Sandbox isolado**: execução de código Python em container efêmero
- **PluginAuditLog**: todas as ações de plugin são registradas para auditoria
- **Isolamento por tenant**: plugins não acessam dados de outros tenants
