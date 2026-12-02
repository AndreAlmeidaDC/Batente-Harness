# Padrões de Código — Python & Agentes de IA

> Status: ativo · Aplica-se a todos os apps do Harness Base PME.
> Regras globais do agente: `~/.config/opencode/AGENTS.md` (persona + princípios).

## 1. Estrutura de apps

```
<app>/
  models.py          # anemia aceitável; regra fica fora
  services.py|services/  # lógica de negócio (coesa)
  views*.py          # HTTP fino, sem regra
  urls.py
  migrations/
  tests/test_*.py
  README.md          # diagrama ASCII + modelos
```

- **Um app = um domínio.** Não importar de `interface_no_code` dentro de `billing_byok` sem necessidade real.
- Camadas: `views → services → models`; nunca `models → views`.

## 2. Coesão e acoplamento

| Regra | Como |
|-------|------|
| SRP | Classe/módulo com um motivo de mudar |
| God file | Dividir por responsabilidade (`views_lista.py`, `services/roteador.py`) |
| Acoplamento | Injetar dependência no `__init__` com default |
| Ciclo | Inverta a dependência ou interface; lazy import só com comentário |
| Duplicação | Um registry, um bridge, um serviço por conceito |

Exemplo de DI leve:

```python
class RoteadorLLM:
    def __init__(self, vault: Vault | None = None) -> None:
        self._vault = vault or obter_adaptador_vault()
```

## 3. Orientação a objetos

| Caso | Use |
|------|-----|
| Valor imutável / resultado | `@dataclass(frozen=True)` |
| Schema de tool/API | Pydantic `BaseModel` |
| Contrato de nó/hierarquia real | `ABC` + `@abstractmethod` |
| Polimorfismo estrutural | `typing.Protocol` |
| Extensão pontual | registry + `@decorator` |
| Estado de grafo | `TypedDict` ou dataclass |

Não force herança; prefira composição.

## 4. Python

- Type hints em **toda** função pública; `X | None`, `list[str]`
- `from __future__ import annotations` em módulos novos
- Docstring de **módulo** obrigatória; Google style nas públicas
- `raise ... from exc`; nunca `except Exception: pass` sem log
- `logger = logging.getLogger(__name__)`
- Nomes de identificadores em **português** (padrão do repo)

## 5. Ecossistema de agentes

| Área | Padrão obrigatório |
|------|-------------------|
| Tools | Pydantic + allowlist em código + audit |
| Grafo | Estado tipado; nodes `ABC`; checkpointer |
| LLM | Roteador; retry 503/429/500 com backoff; custo logado |
| MCP | `mcp_<srv>__<ferr>`; gate; timeout |
| RAG | Fachada única; filtro `tenant_id`; system message |
| Multi-tenant | Toda query/lista escopada por tenant |

## 6. Testes

- Local: `app/tests/test_*.py` (ou `tests.py` legado)
- Nome: `test_*` **nunca** `testa_*`
- Preferir `pytest` + fixtures; `TestCase` Django só quando precisar de `self.client`/transação
- Fakes próprios p/ chat model (ver `agente_runtime/tests/`)
- Cobertura mínima do escopo do PR; não cobrir por cobrir

## 7. Lint e formatação

```bash
ruff check .
ruff format .
python -m pytest <app>/tests/ -q
```

Config: `[tool.ruff]` em `pyproject.toml`. CI falha em erro novo de lint.

## 8. Anti-patterns proibidos

1. `MagicMock`/`unittest.mock` em código de produção
2. Dois registries/bridges paralelos para o mesmo conceito
3. Exportar helpers privados (`_foo`) em `__all__`
4. `except Exception` genérico sem tratamento
5. Credenciais em código ou log
6. God file sem plano de divisão

## 9. PR checklist

- [ ] `ruff check` e `ruff format` limpos
- [ ] Testes do escopo verdes
- [ ] Sem segredos no diff
- [ ] Sem dependência circular nova
- [ ] Docs/README do app atualizados se arquitetura mudou
