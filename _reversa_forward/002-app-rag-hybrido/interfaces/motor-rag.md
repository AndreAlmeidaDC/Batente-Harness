# Interface: Motor RAG (app `rag`)

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO

## Serviço público `recuperar_contexto`

Função pública do app `rag`, consumível por qualquer componente do Harness (context-pipeline, agent-runtime, outros modelos).

### Assinatura

```python
def recuperar_contexto(
    department_id: int,
    consulta: str,
    *,
    top_k: int = 20,
    incluir_grafo: bool = True,
    max_chars: int = 6000,
) -> dict
```

### Request

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `department_id` | int | Escopo obrigatório da recuperação (nunca global) |
| `consulta` | str | Pergunta do usuário/modelo |
| `top_k` | int | Quantidade de chunks vetoriais (padrão 20) |
| `incluir_grafo` | bool | Incluir conhecimento relacional do Neo4j |
| `max_chars` | str | Limite de caracteres do contexto montado |

### Response

```json
{
  "contexto": "<texto formatado em pt-br/markdown>",
  "etapas": {
    "vetor": { "contagem": 20, "amostras": 3 },
    "grafo": { "contagem": 5, "amostras": 3 },
    "duracao_ms": 120
  },
  "fontes": [
    { "tipo": "chunk", "documento": "politicas.pdf", "origem": "seção 3" },
    { "tipo": "entidade", "nome": "Financeiro", "relacao": "PERTENCE_A" }
  ]
}
```

### Erros

| Condição | Comportamento |
|----------|---------------|
| `department_id` inexistente | `Department.DoesNotExist` |
| Base vetorial sem índice | Retorna contexto só do grafo + aviso |
| Neo4j indisponível | Retorna contexto só do vetor + aviso (não quebra a chamada) |
| Egress/LGPD | Conteúdo sensível passa pela política do `filtro_saida.py` quando integrado (fatia seguinte) |

### Idempotência / Timeouts

- Consulta pura: idempotente (sem efeitos colaterais), cada chamada registra `RagQueryLog`.
- Timeout Neo4j: 10s (configurável); fallback gracioso para vetor.
- Timeout embeddings: 30s (batch encode).

## Neo4j (driver Bolt)

| Item | Valor |
|------|-------|
| Protocolo | Bolt (`neo4j://`) |
| Banco | `neo4j` (default) |
| Porta | 7687 |
| Plugin | APOC + Graph Data Science (comunidades em fatia seguinte) |
| Escopo | Toda consulta filtra `tenantId`/`departmentId` |

## Variáveis de ambiente

| Variável | Uso |
|----------|-----|
| `NEO4J_URI` | URI de conexão |
| `NEO4J_USERNAME` | Usuário |
| `NEO4J_PASSWORD` | Senha (referência, não commitada) |
| `CHROMA_DB_PATH` | Caminho do banco vetorial local |

---
Gerado por reversa-plan em 2026-08-19
Sessão: 002-app-rag-hybrido