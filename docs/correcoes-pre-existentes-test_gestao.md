# Plano de correções — falhas pré-existentes em `interface_no_code/test_gestao.py`

## Contexto

As 7 falhas de `interface_no_code/test_gestao.py` já existiam **antes** desta feature (verificado com `git stash` das minhas alterações: mesmo resultado 7 failed / 11 passed). Não são regressões introduzidas pelo PR de hiperparâmetros/canvas. Este plano documenta as causas e as ações para corrigi-las em um PR separado.

## Falhas identificadas

| # | Teste | Erro | Causa provável |
|---|-------|------|----------------|
| 1 | `test_departamento_criar_e_duplicado_rejeitado` | `unique_department_per_tenant` (IntegrityError) | O teste cria um departamento "Geral" sem limpar o banco entre execuções (`--reuse-db` mantém resíduos). Falta `unique_together`/`get_or_create` ou uso de fixtures isoladas. |
| 2 | `test_llm_config_ativo_e_unicidade` | `MultipleObjectsReturned` / `IntegrityError` | Mesma causa: departamento duplicado no banco reutilizado entre testes. |
| 3 | `test_byok_atualizado` | `TypeError: float() argument must be a string or a real number, not 'NoneType'` | `config.max_monthly_budget` é `None` no modelo; o teste faz `float(None)`. Falta default/not null ou default no campo. |
| 4 | `test_chat_avisa_quando_ia_nao_conectada` | Espera 302, recebe 200 | A view não faz redirect quando a IA não está conectada; renderiza a página com erro em vez de redirecionar. |
| 5 | `test_mcp_negado_funcionario_e_criado_por_supervisor` | `MultipleObjectsReturned: get() returned more than one Department` | `Department.objects.get(...)` sem filtro por tenant retorna 2 linhas (resíduo de banco compartilhado). |

## Ações recomendadas (PR separado)

### 1. Isolamento de banco nos testes de `test_gestao.py`
- Substituir criação direta de `Department` por `get_or_create(tenant=..., name=...)` ou limpar fixtures no `teardown`.
- Garantir que cada teste crie seu próprio tenant/departamento, evitando colisão com `--reuse-db`.

### 2. Campo `max_monthly_budget` no modelo de billing
- Verificar `TenantModelConfig.max_monthly_budget` (ou equivalente): adicionar `default=0` / `null=False` ou tratar `None` antes do `float()` na view/serializer.

### 3. View de chat — redirect quando IA não conectada
- Ajustar a view para retornar redirect (302) quando o provedor de IA não estiver configurado, em vez de render 200 com mensagem de erro.

### 4. Consultas `Department.objects.get(...)`
- Substituir por `filter(tenant=tenant).first()` ou adicionar `.distinct()` / filtro por tenant para evitar `MultipleObjectsReturned` em banco com resíduos.

## Critério de aceite

- `python -m pytest interface_no_code/test_gestao.py` → 0 falhas
- Executado isoladamente e com `--reuse-db` (ambos os modos)
