# App `ferramentas` — Tools de Manipulação de Arquivos do SO (`os_arquivo`)

## Visão Geral

O app `ferramentas` é o núcleo compartilhado de tools do Batente (princípio A003: "ferramentas = ToolBus + tools built-in/nativas/determinísticas").

Esta documentação cobre a categoria **`os_arquivo`** — 16 tools unitárias para manipulação de arquivos do sistema operacional, implementadas segundo o princípio **D003: "Código impõe, Prompt sugere"**. O LLM propõe a operação, mas a segurança (sandbox, allowlist, gate humano, quarentena, rate limit, anti-TOCTOU, backup automático) vive no código.

A categoria `os_arquivo` foi blindada com correções de segurança críticas: proteção contra path traversal (incluindo caminhos relativos e symlinks na raiz autorizada), proteção contra execução de comandos perigosos via argumentos de allowlist (ex: `python -c`, `git -c`), anti-TOCTOU com lock de arquivo, rate limit por sessão e gate fail-closed de política de IA.

## Tools da categoria `os_arquivo`

### Leitura (sem aprovação — apenas leitura)

| Tool | Descrição |
|------|-----------|
| `os_arquivo.listar_diretorio` | Lista arquivos/pastas dentro de uma raiz autorizada. Suporta recursivo, padrão de nome (glob) e limite de itens. |
| `os_arquivo.info_arquivo` | Retorna tamanho, mtime, tipo MIME e hash SHA-256 de um arquivo. |
| `os_arquivo.ler_texto` | Lê conteúdo de arquivo texto. Trunca se exceder o limite de bytes configurado. |
| `os_arquivo.calcular_hash` | Calcula hash SHA-256 de um arquivo. Útil para dedup e verificação de integridade. |
| `os_arquivo.encontrar_duplicatas` | Agrupa arquivos por hash dentro de uma raiz, retornando grupos de duplicatas. |

### Escrita (requer aprovação humana)

| Tool | Descrição |
|------|-----------|
| `os_arquivo.criar_pasta` | Cria diretório dentro de uma raiz autorizada. |
| `os_arquivo.escrever_arquivo` | Cria ou sobrescreve arquivo. Modo `criar` falha se o arquivo já existe; `sobrescrever` substitui o conteúdo. |
| `os_arquivo.editar_arquivo` | Edição cirúrgica de arquivo. Substitui texto ou linha específica. Faz backup automático antes de editar. |
| `os_arquivo.copiar_arquivo` | Copia arquivo dentro da raiz autorizada. Opção de sobrescrever destino existente. |
| `os_arquivo.mover_arquivo` | Move/renomeia arquivo dentro da raiz autorizada. |
| `os_arquivo.renomear_arquivo` | Renomeia arquivo in-place dentro da raiz. |

### Exclusão (requer aprovação humana + quarentena)

| Tool | Descrição |
|------|-----------|
| `os_arquivo.excluir_arquivo` | Move arquivo para `_quarentena/` (soft-delete). Nunca apaga de fato. Retentível por 30 dias. |
| `os_arquivo.excluir_pasta_vazia` | Remove pasta apenas se estiver vazia. |
| `os_arquivo.restaurar_da_quarentena` | Restaura um arquivo da quarentena para seu local original ou outro destino. |

### Organização (requer aprovação humana)

| Tool | Descrição |
|------|-----------|
| `os_arquivo.organizar_por_extensao` | Move arquivos para subpastas organizadas por extensão (ex: `.pdf` → `pdf/`). |
| `os_arquivo.limpar_temporarios` | Move arquivos temporários antigos (padrão: `*.tmp`, mais de 7 dias) para a quarentena. |

## Modelo de Dados

| Modelo | Descrição |
|--------|-----------|
| `RaizAutorizada` | Caminho absoluto autorizado por tenant/department com modo (leitura/leitura+escrita), tamanho máximo, profundidade máxima e contagem máxima de listagem. |
| `PacoteMudancas` | Pacote de mudanças aguardando aprovação humana. Contém status, hash do pacote, criador, aprovador e timestamps. |
| `OperacaoArquivo` | Operação individual dentro de um pacote. Registra tool, ação, caminhos origem/destino, hash antes/depois, preview, risco, requer_aprovacao, status e resultado. |
| `FileOperationLog` | Log de auditoria imutável com `tenant_id` desnormalizado para consultas rápidas por tenant. Registra caminho origem/destino, hashes, operador e timestamp. |

## Segurança e Blindagem

A categoria `os_arquivo` foi desenhada com defesa em profundidade:

| Controle | Implementação | Efeito |
|----------|---------------|--------|
| **Sandbox-first** | Todo caminho resolvido contra `RaizAutorizada` via `resolver_caminho()` | Agente nunca toca no FS real diretamente |
| **Path traversal** | `.resolve()` + `is_relative_to(raiz)` + bloqueio de raiz como symlink | Impede `../` e symlink escape |
| **Modo de operação** | Escrita bloqueada em raízes modo `leitura` | Leitura-only respeitada estritamente |
| **Tamanho máximo** | `tamanho_max_arquivo_mb` verificado antes de gravação/leitura | Impede DoS por arquivo grande |
| **Gate de aprovação** | `PacoteMudancas` + `OperacaoArquivo` exigem aprovação humana | Leitura não precisa; escrita/exclusão/organização exigem |
| **Quarentena** | Exclusão move para `_quarentena/` (soft-delete, 30 dias) | Reversível via `restaurar_da_quarentena` |
| **Rate limit** | Máximo 60 operações/minuto por `(tenant_id, session_id)`, via Redis | Previne loop destrutivo |
| **Anti-TOCTOU** | Lock exclusivo por caminho (`fcntl.flock`) + verificação atômica de `hash_antes` | Previne aplicação em estado alterado |
| **Backup automático** | Cópia do arquivo original em `_quarentena/_backup/` por 7 dias | Recuperação antes de edições |
| **Fail-closed (IA)** | Sem política de IA ativa ⇒ todas as tools `os_arquivo` bloqueadas | Sem política, nada funciona |
| **Auditoria** | `SecurityEvent` + `FileOperationLog` com `tenant_id` desnormalizado | Todas violações e operações registradas |

## Configuração (settings)

| Setting | Default | Descrição |
|---------|---------|-----------|
| `FERRAMENTAS_OS_RATE_LIMIT_MAX_OPERACOES` | `60` | Máx. operações por janela de rate limit |
| `FERRAMENTAS_OS_RATE_LIMIT_JANELA_SEGUNDOS` | `60` | Tamanho da janela de rate limit em segundos |
| `FERRAMENTAS_OS_QUARANTENIA_DIR` | `data/quarentena` | Diretório base da quarentena |
| `FERRAMENTAS_OS_BACKUP_RETENCAO_DIAS` | `7` | Retenção de backups automáticos em dias |
| `FERRAMENTAS_OS_QUARANTENIA_DIAS` | `30` | Retenção de arquivos em quarentena em dias |
| `FERRAMENTAS_OS_LOCK_DIR` | `data/locks` | Diretório de arquivos de lock (anti-TOCTOU) |

## Arquivos do App

| Arquivo | Responsabilidade |
|---------|------------------|
| `models.py` | `RaizAutorizada`, `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog` |
| `caminhos.py` | `resolver_caminho()` blindado, decorator `@com_caminhos` |
| `services/tools_leitura.py` | 5 tools de leitura (listar_diretorio, info_arquivo, ler_texto, calcular_hash, encontrar_duplicatas) |
| `services/tools_escrita.py` | 6 tools de escrita (criar_pasta, escrever_arquivo, editar_arquivo, copiar_arquivo, mover_arquivo, renomear_arquivo) + backup automático |
| `services/tools_exclusao.py` | 3 tools de exclusão + quarentena (excluir_arquivo, excluir_pasta_vazia, restaurar_da_quarentena) |
| `services/tools_organizacao.py` | 2 tools de organização (organizar_por_extensao, limpar_temporarios) |
| `services/rate_limit.py` | Rate limit por sessão (Redis) |
| `services/file_lock.py` | Lock exclusivo por caminho (`fcntl.flock`) |
| `views.py` | UI de CRUD de raízes autorizadas (HTMX) |
| `urls.py` | URLs de raízes autorizadas |
| `tests/test_resolver_caminho.py` | Testes de caminho (traversal, symlink, isolamento, raiz inativa) |
| `tests/test_toctou.py` | Testes de TOCTOU, lock e concorrência |
| `README.md` | Este documento |

## Testes

```bash
python -m pytest -q ferramentas/tests/test_resolver_caminho.py
python -m pytest -q ferramentas/tests/test_toctou.py
```

## Rastreabilidade

Todo arquivo `.py` tem a linha `# TRACE: 008-alta-coesao-baixo-acoplamento | ...` conforme `TR001`. A rastreabilidade é validada por `scripts/validate_traceability.py`.

## Exemplos de Uso

### Listar diretório de uma raiz autorizada
```python
from ferramentas.services.tools_leitura import listar_diretorio

resultado = listar_diretorio(
    caminho="relatorios/",
    contexto={"tenant_id": str(tenant.id), "department_id": str(dept.id)},
    recursivo=True,
    padrao="*.pdf",
    limite=100,
)
```

### Escrever arquivo (requer aprovação via PacoteMudancas)
```python
from ferramentas.services.tools_escrita import escrever_arquivo

resultado = escrever_arquivo(
    caminho="relatorios/vendas_2024.pdf",
    conteudo="conteudo do arquivo...",
    contexto={
        "tenant_id": str(tenant.id),
        "session_id": str(sessao.id),
        "agente_id": str(agente.id),
    },
    modo="criar",
)
```

### Excluir arquivo (quarentena)
```python
from ferramentas.services.tools_exclusao import excluir_arquivo

resultado = excluir_arquivo(
    caminho="relatorios/antigo.pdf",
    contexto={
        "tenant_id": str(tenant.id),
        "session_id": str(sessao.id),
        "agente_id": str(agente.id),
    },
)
# O arquivo vai para _quarentena/YYYYMMDD_HHMMSS/antigo.pdf
```

## Segurança em Produção

- Nunca defina `FERRAMENTAS_OS_RATE_LIMIT_MAX_OPERACOES` muito alto em produção.
- Sempre configure `FERRAMENTAS_OS_QUARANTENIA_DIR` em um diretório isolado.
- Revise regularmente o `FileOperationLog` para detecção de operações anômalas.
- Mantenha backups do diretório de quarentena para recuperação de desastres.
