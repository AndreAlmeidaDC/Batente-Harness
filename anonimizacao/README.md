# App `anonimizacao` — Isolamento de Dados Pessoais (LGPD)

## Propósito

App dedicado e isolado à detecção e anonimização de dados pessoais sensíveis
(PII) conforme a LGPD (Lei 13.709/2018), Art. 11.

Foi criado separado dos demais apps para que qualquer atualização nas regras
de anonimização (novos tipos de dado, novas máscaras, mudança de regex) não
exija alteração em `billing_byok`, `agente_runtime`, `observabilidade` ou
qualquer outro domínio do projeto.

## Estrutura

```
anonimizacao/
  __init__.py
  apps.py
  models.py          # RegraAnonimizacao (configuração futura por tenant)
  services/
    __init__.py
    pii_detector.py  # Detecção de CPF, CNPJ, RG, telefone, e-mail, senha, cartão
    anonimizador.py  # AnonimizadorLLM (pré-LLM) e AnonimizadorLog (pós-fato)
  tests/
    test_pii_detector.py
    test_anonimizador.py
  urls.py            # Vazio por enquanto; endpoints futuros
  README.md
```

## Fluxos suportados

### 1. Pré-LLM (sanitização antes de enviar para provedor externo)

```python
from anonimizacao.services.anonimizador import AnonimizadorLLM

anonimizador = AnonimizadorLLM()
texto_seguro = anonimizador.sanitizar(texto_usuario)
# ou para lista de mensagens:
mensagens_seguras = anonimizador.sanitizar_mensagens(mensagens)
```

### 2. Pós-fato (anonimização de logs de rastreio)

```python
from anonimizacao.services.anonimizador import AnonimizadorLog

anonimizador = AnonimizadorLog()
detalhe_seguro = anonimizador.sanitizar_detalhe(evento.detalhe)
```

## Integração com o Roteador LLM

No `billing_byok/services/roteador.py`, antes de montar o `body` da chamada
`httpx.post`, chame:

```python
from anonimizacao.services.anonimizador import AnonimizadorLLM

anonimizador = AnonimizadorLLM()
body = anonimizador.sanitizar_mensagens(body.get("messages", []))
```

## Testes

```bash
python -m pytest anonimizacao/tests/ -q
```

## Padrões do projeto

- Type hints em todas as funções públicas
- `from __future__ import annotations`
- Docstring de módulo (Google style)
- Identificadores em português
- Nenhuma dependência de modelos Django nos services (testáveis isoladamente)
