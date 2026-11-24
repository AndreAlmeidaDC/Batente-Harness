# Agente Summary: Correção de Import EpochAdapter

## Problema
O Celery beat/worker falhava com:
```
ModuleNotFoundError: No module named 'agente_runtime.services.escopo_epochdb'
```

## Causa Raiz
`memoria_agentica/services/epoch_adapter.py` importava `metadados_escopo` e `filtros_escopo` de um módulo que não existe: `agente_runtime.services.escopo_epochdb`.

## Solução Aplicada

### Código Fonte
**Arquivo:** `memoria_agentica/services/epoch_adapter.py`, linha 21

```python
# Antes (INCORRETO):
from agente_runtime.services.escopo_epochdb import (
    metadados_escopo,
    filtros_escopo,
)

# Depois (CORRETO):
from rag.services.escopo_epochdb import (
    metadados_escopo,
    filtros_escopo,
)
```

### Documentação Atualizada
**Arquivo:** `_reversa_sdd/memoria_agentica/design.md`
- Added note about the import correction
- Documents that `agente_runtime.services.escopo_epochdb` doesn't exist

### Docstrings em Português
Traduzi os seguintes docstrings para português brasileiro:
- `Two-phase commit` → `Compromisso de duas fases`
- `Supersede por aplicação` → `Sobrescrito por aplicação`
- `Snapshot pronto para injeção no system prompt (Working Memory)` → `Snapshot pronto para injeção no system prompt (Memória de Trabalho)`
- Comentário de pragma: `em dev` → `em ambiente de desenvolvimento`

### Verificação
```
✅ from memoria_agentica.services.epoch_adapter import EpochAdapter  # funciona
✅ Todos os 14 métodos do EpochAdapter acessíveis
✅ Módulo rag.services.escopo_epochdb usado por 5+ outros componentes RAG
✅ Erro ModuleNotFoundError resolvido
```

### Arquivos Modificados
1. `memoria_agentica/services/epoch_adapter.py` - import corrigido + docstrings traduzidas
2. `_reversa_sdd/memoria_agentica/design.md` - anotação sobre a correção

### Status
**Correção concluída e verificada.** O Celery agora iniciará sem o erro de módulo inexistente.