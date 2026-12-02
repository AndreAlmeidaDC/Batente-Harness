# Sandbox de Execução de Agentes

> **App:** `permissoes` · **Módulo:** `permissoes/sandbox.py` · **Ação:** T136 (integrar sandbox real ao runtime)
> **Status:** implementado para provider `docker`; E2B e Daytona previstos mas não configurados (fail-closed).

---

## O que é

A **sandbox de execução** é o gateway único e descartável de execução externa de código do Harness Base PME. Todo processo externo de execução de código gerado por agentes (ex: `executar_codigo_sandbox`, `run_command`, tools de I/O como `file_skill_office`) passa por aqui.

Nunca roda no processo principal do Django. Se não há Docker disponível ou o provedor não está configurado, a chamada levanta `SandboxIndisponivel` (**fail-closed**, sem fallback local).

---

## Por que existe

| Razão | Detalhe |
|-------|---------|
| **Isolamento** | Código de agente roda em contêiner efêmero, separado do processo Django e do host. |
| **Zero-trust** | Nenhum comando ou caminho é confiado por padrão: allowlist de comandos, validação de caminho contra traversal, rede desabilitada. |
| **Descartável** | Cada instância é provisionada por sessão e destruída após o uso (ciclo de vida garantido por task de limpeza). |
| **Segredo fora do container** | Chaves de API nunca residem no contexto do agente nem no filesystem da sandbox (apenas referências de Vault, injetadas na camada de transporte). |
| **Auditoria** | Toda violação (comando negado, path traversal, egress negado) é registrada em `SecurityEvent` (best-effort, não silencia). |

---

## Como funciona

### Arquitetura

```
permissoes/sandbox.py          # Gateway único (interface Sandbox + SandboxDocker)
permissoes/interceptador.py    # Allowlist de comandos + anti path traversal
permissoes/caminhos.py         # Resolução de caminhos escopada por tenant/department
permissoes/tasks.py            # limpar_sandboxes_orfas (beat, ciclo de vida)
permissoes/models.py           # SandboxInstance, SecurityEvent
ferramentas/caminhos.py        # Decorator com_caminhos para tools de I/O
```

### Fluxo de execução de código (`executar_codigo`)

1. Valida o workspace (se informado): deve existir sob `data/sandbox` do host (T135).
2. Monta o script Python com instalação de dependências (validadas como tokens pip) + código do usuário (`_montar_script`).
3. Executa em contêiner efêmero `docker run --rm --network none` com `FLAGS_ENDURECIDAS`.
4. Retorna dict com `sucesso`, `stdout`, `stderr`, `retorno` e `provider`.
5. Timeout vira `retorno=-1`; `FileNotFoundError` (Docker ausente) levanta `SandboxIndisponivel`.

### Fluxo de comando (`run_command`)

1. Valida o comando contra a allowlist (`InterceptadorDePermissoes.validar_comando`).
2. Valida cada caminho absoluto do comando contra a raiz `/sandbox` do contêiner.
3. Executa via `docker exec instance_id sh -c <comando>`.

### Endurecimento do contêiner (`FLAGS_ENDURECIDAS`)

Todos os contêineres sobem com:

| Flag | Efeito |
|------|--------|
| `--network none` | Sem rede (egress bloqueado fisicamente) |
| `--memory 256m` | Limite de memória |
| `--cpus 0.5` | Limite de CPU |
| `--pids-limit 64` | Limite de processos |
| `--read-only` | Rootfs somente-leitura |
| `--cap-drop ALL` | Sem capabilities do Linux |
| `--security-opt no-new-privileges` | Sem elevação de privilégio |
| `--user 65534:65534` | Usuário sem privilégios (nobody) |
| `--tmpfs /tmp:rw,nosuid,nodev,size=256m` | Único ponto de escrita (pip instala aqui) |

### Workspace do tenant (T135)

A raiz de arquivos de um tenant/department é:

```
data/sandbox/<tenant_id>/<department_id>/
```

- `ferramentas/caminhos.raiz_sandbox()` resolve esse caminho.
- `ferramentas/caminhos.resolver_caminho()` valida que caminhos vindos do LLM fiquem dentro da raiz (bloqueia traversal, vazio e absoluto alheio).
- O decorator `com_caminhos` aplica a validação automaticamente nos parâmetros de caminho das tools.
- Na sandbox Docker, o workspace é montado em `/sandbox` dentro do contêiner.

### Provedores disponíveis

| Provedor | Status | Observação |
|----------|--------|------------|
| `docker` | ✅ Implementado | `SandboxDocker`, imagem `python:3.11-slim` |
| `e2b` | ❌ Não configurado | `obter_sandbox()` levanta `SandboxIndisponivel` |
| `daytona` | ❌ Não configurado | `obter_sandbox()` levanta `SandboxIndisponivel` |
| qualquer outro | ❌ Não configurado | `obter_sandbox()` levanta `SandboxIndisponivel` |

A seleção do provedor é feita por `obter_sandbox()`, que lê `settings.SANDBOX_PROVIDER` (default `"docker"`). Provedor desconhecido → `SandboxIndisponivel` (fail-closed).

---

## Versão VM

### Configuração

O provedor VM executa código em uma máquina virtual remota via SSH. Configurável via settings:

| Variável / Setting | Default | Descricao |
|--------------------|---------|-----------|
| `SANDBOX_PROVIDER` | `"docker"` | Use `"vm"` para ativar o provedor VM |
| `SANDBOX_VM_HOST` | `""` | Hostname/IP da VM |
| `SANDBOX_VM_USER` | `""` | Usuário SSH |
| `SANDBOX_VM_KEY_PATH` | `""` | Caminho da chave privada SSH |
| `SANDBOX_VM_PORT` | `22` | Porta SSH |
| `SANDBOX_VM_IMAGEM` | `"ubuntu-22.04"` | Imagem/SO da VM (informativo) |

Exemplo de `.env`:

```env
SANDBOX_PROVIDER=vm
SANDBOX_VM_HOST=10.0.0.50
SANDBOX_VM_USER=harness
SANDBOX_VM_KEY_PATH=/home/operador/.ssh/id_ed25519
SANDBOX_VM_PORT=22
```

### Operação

- **Provisionamento:** confirma que a VM está online via SSH (`test -f /etc/hostname && echo vm-online`) e registra a instância em `SandboxInstance` (provider=`vm`).
- **Execução de código:** copia o script Python via `scp` para `/tmp/harness_script.py` na VM, instala dependências pip em `/tmp/pkgs` e executa via `ssh` (`python3 /tmp/harness_script.py`).
- **Execução de comando:** valida allowlist e caminho, depois executa via `ssh <user>@<host> sh -c "<comando>"`.
- **Destruição:** encerra a sessão SSH e marca a instância como destruída no banco.

### Fail-closed

Se `SANDBOX_VM_HOST`, `SANDBOX_VM_USER` ou `SANDBOX_VM_KEY_PATH` não estiverem configurados, `obter_sandbox()` levanta `SandboxIndisponivel`. O agente não executa código externo sem sandbox ativa.

---

## Versão Docker

### Imagem

- Default: `python:3.11-slim`
- Configurável via `settings.SANDBOX_IMAGEM`
- Nota histórica: a imagem antiga `harness-pme-sandbox:latest` foi removida porque não havia Dockerfile no repo e apontava para uma imagem inexistente.

### Provisionamento (`provisionar`)

```bash
docker run -d --network none \
  --memory 256m --cpus 0.5 --pids-limit 64 \
  --read-only --cap-drop ALL \
  --security-opt no-new-privileges \
  --user 65534:65534 \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m \
  --env HOME=/tmp \
  --env PYTHONDONTWRITEBYTECODE=1 \
  --name sandbox-<session_id[:8]> \
  <imagem> sleep infinity
```

A instância é registrada em `SandboxInstance` (provider=`docker`, status=`provisioned`).

### Execução de código (`executar_codigo`)

```bash
docker run --rm --network none \
  <FLAGS_ENDURECIDAS> \
  -v <script.py>:/app/script.py:ro \
  [-v <workspace>:/sandbox] \
  <imagem> python /app/script.py
```

- O script é escrito em arquivo temporário no host, montado read-only no contêiner.
- Dependências pip são instaladas em `/tmp/pkgs` (tmpfs, único ponto de escrita).
- Timeout padrão: 60 segundos.

### Execução de comando (`run_command`)

```bash
docker exec <instance_id> sh -c "<comando>"
```

O comando deve começar com um item da allowlist: `pytest`, `ruff`, `git`, `python`, `mkdir`, `cp`.

### Destruição (`destruir`)

```bash
docker rm -f <instance_id>
```

A instância é marcada como `destroyed` em `SandboxInstance` com `destroyed_at` preenchido.

### Ciclo de vida automático

A task Celery `permissoes.tasks.limpar_sandboxes_orfas` (agendada no `CELERY_BEAT_SCHEDULE`, a cada 600s) destrói instâncias `provisioned` com mais de 60 minutos. Se o provedor estiver indisponível, a limpeza é pulada com log (não derruba o beat).

---

## Versão VM

Não há implementação de VM (máquina virtual) no código. A sandbox roda em **contêiner Docker**, não em VM.

Os provedores `e2b` e `daytona` (microVMs efêmeras para produção) estão previstos na interface `Sandbox` e em `obter_sandbox()`, mas lançam `SandboxIndisponivel` com a mensagem "Provedor E2B/Daytona ainda não configurado neste ambiente." Qualquer tentativa de usá-los em produção resulta em falha fechada — o agente não executa código externo sem sandbox ativa.

---

## Modelo de dados

### `SandboxInstance`

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `id` | UUID (PK) | Identificador |
| `session` | FK → `AgentSession` | Sessão proprietária |
| `provider` | CharField(20) | Provedor (ex: `docker`) |
| `instance_id` | CharField(200) | ID da instância no provedor |
| `status` | Choice | `provisioned` / `destroyed` |
| `provisioned_at` | DateTimeField | Momento da criação |
| `destroyed_at` | DateTimeField | Momento da destruição (nullable) |

### `SecurityEvent` (eventos relacionados à sandbox)

| Tipo | Descricao |
|------|-----------|
| `path_traversal` | Tentativa de acesso a caminho fora da sandbox |
| `comando_negado` | Comando fora da allowlist |
| `egress_negado` | Conexão de rede externa bloqueada |
| `sandbox_destruida` | Sandbox destruída após sessão |

---

## Configurações

| Variável / Setting | Default | Descricao |
|--------------------|---------|-----------|
| `SANDBOX_PROVIDER` | `"docker"` | Provedor de sandbox (`docker`, `e2b`, `daytona`) |
| `SANDBOX_IMAGEM` | `"python:3.11-slim"` | Imagem Docker usada pelos contêineres |
| `CELERY_BEAT_SCHEDULE` | — | Inclui `limpar-sandboxes-orfas` a cada 600s |

Requisitos de ambiente para o provider Docker:

- Daemon Docker rodando no host
- Imagem `python:3.11-slim` (ou configurada em `SANDBOX_IMAGEM`) disponível localmente

---

## Testes

```bash
uv run python -m pytest permissoes/tests/test_sandbox_runtime.py -v
uv run python -m pytest plugin/nativos/data_scientist/tests/test_executar_codigo_sandbox.py -v
```

Os testes rodam sem Docker (injetam um `runner` falso em `SandboxDocker(runner=...)`), cobrindo:

- Isolamento por argv (comando fora da allowlist é bloqueado)
- Instalação de dependências validadas como token pip
- Fail-closed sem Docker (`FileNotFoundError` → `SandboxIndisponivel`)
- Timeout de execução
- Workspace montado em `/sandbox` e bloqueado fora de `data/sandbox`
- Allowlist de comandos e validação de caminhos (`python /etc/passwd` negado; `python /sandbox/x.py` permitido)
- Provedor retornado por `obter_sandbox()`
- Montagem do script (`_montar_script`)
- Provisionamento e destruição com banco
- Task de limpeza de sandboxes órfãs

---

## Segurança (resumo)

- **Fail-closed:** sem Docker ou provedor inválido → erro, nunca execução no host.
- **Rede desabilitada:** `--network none` impede exfiltração.
- **Allowlist de comandos:** apenas `pytest`, `ruff`, `git`, `python`, `mkdir`, `cp`.
- **Anti path traversal:** normalização de caminho e comparação com raiz `/sandbox` (contêiner) e `data/sandbox/<tenant>/<department>` (host).
- **Rootfs somente-leitura:** escrita restrita a `/tmp` (tmpfs, 256MB).
- **Sem privilégios:** usuário nobody, `--cap-drop ALL`, `--security-opt no-new-privileges`.
- **Auditoria best-effort:** violações gravadas em `SecurityEvent` mesmo com banco indisponível (falha logada, nunca silenciosa).
