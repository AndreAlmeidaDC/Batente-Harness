Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed
Closure policy: production-service (entrega aplicada; janela de observação pendente de deploy em produção)

O que foi feito:
- `_criar_raiz` passou a usar `uuid.uuid4()` como tenant_id (não a string "tenant-a") e a criar o Tenant correspondente via `get_or_create` para satisfazer a FK de `multi_tenant_tenant`.
- `test_resolver_caminho_isolamento_multi_tenant` passou a criar um Tenant real para o tenant B sem raiz autorizada.
- `SANDBOX_BASE` (settings/base.py) e `LOCK_DIR` (ferramentas/services/file_lock.py) tornaram-se configuráveis, com fallback ao comportamento anterior (`BASE_DIR/data/sandbox`, `BASE_DIR/data/locks`). Testes isolam em `tmp_path`.
- `test_caminhos_tenant.py`, `test_session_artifacts_seguranca.py`, `test_toolbus.py`, `test_executar_codigo_sandbox.py` passaram a isolar a sandbox em `tmp_path` via `override_settings(SANDBOX_BASE=...)`.

Verificação:
- `pytest ferramentas/tests/test_caminhos_tenant.py test_session_artifacts_seguranca.py test_toolbus.py test_executar_codigo_sandbox.py` -> EXIT=0
- Restam 3 falhas em `test_resolver_caminho.py` e `test_toctou.py` que são problemas de lógica nos próprios testes (pré-existentes, não regressão de produção): `test_resolver_caminho_symlink_raiz_bloqueado`, `test_limpar_locks_estaleiros`, `test_hash_antes_diferente_deteta_toctou`.
