# Operação: backup, restore, rollback e upgrade

> Runbook do Harness Base PME em produção. Complementa
> `docs/standards/cicd.md` (gates de PR) e a seção 0 de `docs/distribuicao.md`
> (deploy). Tudo aqui foi executado de verdade contra o Compose de
> desenvolvimento durante a implementação (T197/T198).

## 0. Princípios

| Princípio | Como aparece aqui |
|-----------|-------------------|
| O PostgreSQL é a fonte de verdade | Backup cobre o Postgres (dump) + o volume `epochdb_data` (tar quiescido, seção 1.1); o índice EpochDB também é reconstruível por reindexação; sandbox e checkpointer são efêmeros. |
| Backup só vale se foi restaurado | `restore_drill.sh` é executado mensalmente; backup não verificado é backup inexistente. |
| Nada de restore em produção sem antes um drill | O drill roda num banco descartável; produção só entra em cena no incidente real. |
| Recoverência por tag | Toda release é imutável (`HARNESS_VERSION`/tag `vX.Y.Z`); o rollback é trocar a tag, não reescrever código. |
| Segredo fora do backup | O dump tem dados de negócio; a chave BYOK está no Vault, não no banco. `backups/` é ignorado pelo Git e pela imagem. |
| `.vault/` é material de desenvolvimento | O `VaultMock` grava a chave Fernet em `.vault/*.meta`, ao lado do token cifrado — aceitável só em dev/teste. Fora de DEBUG o mock é recusado no boot (T176); em produção use o adaptador real (T010) e trate `.vault/` como descartável, nunca como backup. |

## 1. Backup

```bash
scripts/backup.sh                      # dump + manifesto + rotação (mantém 7)
KEEP_BACKUPS=30 scripts/backup.sh      # janela maior
scripts/backup.sh --dir /mnt/backups    # destino externo
```

O que o script faz:

1. `pg_dump -Fc` executado **dentro do container** `postgres` (produção não publica porta do banco — T177), com `--no-owner --no-privileges` para que o restore funcione em qualquer servidor.
2. Grava `backups/<UTC>/harness.dump` + `manifest.json` com versão do app, versão do PostgreSQL, tamanho, **sha256** e a **contagem exata de linhas por tabela** (o catálogo do Postgres só tem estimativa; o drill compara o exato).
3. Aborta se o dump sair vazio, para não destruir o último backup bom.
4. Rotaciona mantendo os `KEEP_BACKUPS` diretórios mais recentes.

Agendamento (no host, crontab do operador):

```cron
# 03:17 daily — dump e rotação
17 3 * * * cd /opt/harness && KEEP_BACKUPS=14 scripts/backup.sh >> /var/log/harness-backup.log 2>&1
```

Sinais de alarme: diretório novo ausente, `manifest.json` sem tabelas, ou tamanho < 80% da média das últimas execuções.

## 1.1 Backup do EpochDB (volume `epochdb_data`, quiescido — M10)

O índice EpochDB (HNSW em RAM + Parquet/WAL em disco) **não admite hot-copy**:
copiar o volume com o serviço escrevendo corrompe o backup. Procedimento:

```bash
# 1. parar só o escritor (app/celery continuam no ar, RAG degrada p/ "indisponível")
docker compose stop epochdb
# 2. copiar quiescido (fora do container, no host)
tar -czf backups/epochdb-$(date -u +%Y%m%dT%H%M%SZ).tar.gz \
  -C "$(docker volume inspect -f '{{.Mountpoint}}' harness-pme_epochdb_data 2>/dev/null || echo /var/lib/docker/volumes/harness-pme_epochdb_data/_data)" .
# 3. voltar
docker compose up -d epochdb
# 4. conferir: GET /health dentro do container
docker compose exec -T epochdb curl -fsS http://localhost:8001/health
```

Agende junto do dump do Postgres (mesma janela, seção 1): os dois juntos
formam o ponto de restauração. Alternativa sem backup de volume: **reindexar**
os documentos (`RagDocumento` PENDING → pipeline) — o Postgres guarda os
documentos-fonte, então o índice é sempre reconstruível.

Retenção do volume: acompanha o `KEEP_BACKUPS` do Postgres (padrão 7);
após upgrade validado, mantenha 1 tar da versão anterior até a próxima
janela (rollback de índice = restaurar tar + reindexar o delta).

## 1.2 Purga LGPD de tenant no EpochDB (offboarding)

Remover o tenant do Postgres **não** apaga o índice vetorial. O offboarding
completo exige a rota do wrapper multi-tenant (RF-09, idempotente):

```bash
# de dentro da rede do Compose (o serviço não tem porta no host):
docker compose exec -T app python -c "
import os, urllib.request, json
base = os.environ.get('EPOCHDB_URL', 'http://epochdb:8001').rstrip('/')
req = urllib.request.Request(base + '/purge_tenant',
    data=json.dumps({'tenant': '<UUID-DO-TENANT>', 'hard': True}).encode(),
    headers={'Content-Type': 'application/json'})
print(urllib.request.urlopen(req, timeout=30).read().decode())
"
# esperado: {"status": "purga_ok"}
```

Ordem de offboarding: (1) purge EpochDB, (2) `limpar_retidos(tenant_id, ...)`
para as 7 tabelas Django, (3) apagar/expirar o tenant no Postgres. Segunda
chamada com o mesmo tenant retorna sucesso (idempotente) — seguro repetir
para auditar. Registre tenant, data e resultado para a evidência (C-03).

## 1.3 Sandbox de arquivos e permissões do volume `./data` (opção A, aprovada)

**Problema:** o app roda como `harness` (uid 999, non-root) e o bind mount
`./data:/app/data:z` herda dono/permissões do host. Ferramentas de arquivo
(`gerar_excel`, `gerar_pdf`, etc.) escrevem na sandbox
`/app/data/sandbox/<tenant>/<dept>/`; sem permissão de escrita, a tool falha
com `Permission denied` (falha fechada, sem vazamento).

**Decisão aprovada (A — init one-shot, privilégios mínimos):**
- Serviço `init-data` no `docker-compose.yml`, mesma imagem, `user: "0:0"`,
  `restart: "no"`, comando idempotente que faz `mkdir -p` + `chown -R
  harness:harness` **apenas** em diretórios graváveis: `/app/data/sandbox` e
  `/app/data/locks` (não toca `/app`, nem código, nem banco).
- `migrate`, `app`, `celery`, `celery-beat` dependem de `init-data` com
  `condition: service_completed_successfully`.
- O processo da aplicação continua `USER harness` em runtime; root só existe
  dentro do container efêmero de init (dupla barreira: container + app non-root).
- `SANDBOX_PROVIDER` para execução de código continua separado: em prod
  `docker` é rejeitado (`settings/_producao.py`); a sandbox de arquivos aqui é
  contenção de caminho, não execução arbitrária.

**Não fazer:** `chmod 777` no host, rodar app como root, chown recursivo em
`/app/data` inteiro sem escopo, ou usar sudo no host como procedimento normal.

**Artefatos de sessão:** `SessionArtifact` registra arquivos gerados por tools na
sandbox e os expõe para download autenticado (sessão/tenant). Os arquivos vivem
no volume `./data/sandbox/...`; seguem o ciclo de vida do volume (não são backupados
pelo dump do Postgres). A política de retenção/purge de artefatos deve ser alinhada
à retenção de sessão/sandbox.

## 1.4 Acesso local: HTTP na 8000 (a porta não fala TLS)

O Compose publica `8000:8000` com **gunicorn em HTTP puro**. Abrir
`https://localhost:8000` resulta em `ERR_TIMED_OUT` / `Connection timed out` —
não é bug nem firewall: não há handshake TLS nessa porta. Use
`http://localhost:8000`.

`SECURE_SSL_REDIRECT` (`.env`) é o interruptor único do conjunto TLS:

| Valor | Efeito |
|-------|--------|
| `False` (dev/local) | sem redirect para https, cookies de sessão/CSRF **sem** `Secure`, HSTS desligado, CSP sem `upgrade-insecure-requests` |
| `True` (produção, atrás de proxy TLS) | redirect 301, cookies `Secure`, HSTS 1 ano, CSP com upgrade |

O estado meio-ligado (redirect desligado + cookie `Secure`) quebra o login no
navegador: o cookie de sessão é descartado e o usuário volta para a tela de
login. Já o `upgrade-insecure-requests` na CSP reescreve `/static/...` para
https e a página abre sem CSS/JS. Por isso `settings/prod.py` deriva todos os
flags de `perfil_http()` (`settings/_producao.py`), nunca de valores soltos.

Em produção real, mantenha `SECURE_SSL_REDIRECT=True` e termine o TLS no proxy
(`SECURE_PROXY_SSL_HEADER`); o healthcheck interno continua isento
(`SECURE_REDIRECT_EXEMPT`) para o Docker não marcar o container como unhealthy.

## 2. Restore (drill e incidente)

### 2.1 Drill — prova de recuperabilidade, sem risco

```bash
scripts/restore_drill.sh                              # backup mais recente
scripts/restore_drill.sh backups/20260925T031700Z      # backup específico
scripts/restore_drill.sh --manter                     # deixa o banco de drill para inspecionar
```

Sequência: valida sha256 → cria `harness_restore_check` → `pg_restore --exit-on-error` →
compara contagem de **cada tabela** do manifesto → descarta o banco. Só retorna 0 se tudo
conferir. **Produção nunca é tocada.** Rodar mensalmente e arquivar a saída.

### 2.2 Restore real (incidente)

1. Pare o tráfego: `docker compose stop app celery celery-beat`.
2. Backup **imediatamente antes** de qualquer escrita: `scripts/backup.sh` (preserva o estado atual para investigação).
3. Recrie o banco e restaure:
   ```bash
   docker compose exec -T postgres psql -U "$POSTGRES_USER" -d postgres \
     -c "DROP DATABASE IF EXISTS $POSTGRES_DB;" -c "CREATE DATABASE $POSTGRES_DB;"
   docker compose exec -T postgres pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
     --no-owner --no-privileges --exit-on-error < backups/<id>/harness.dump
   ```
4. **Valide a versão do schema**: o dump é do deploy anterior; se o app já rodou migrations novas, o restore precisa de `scripts/upgrade.sh` na sequência (seção 4) para reprocessar as migrations posteriores ao dump.
5. Suba e verifique: `docker compose up -d app celery celery-beat` e `curl -s localhost:8000/health/` → `{"status":"ok","versao":...}`.
6. Registre o incidente: quais backups foram testados, quanto tempo levou, o que faltou.

## 3. Rollback

| Situação | Ação | Cuidado |
|----------|------|---------|
| Bug de código, schema inalterado | `HARNESS_VERSION=<anterior> docker compose up -d app celery celery-beat` | Não precisa de migration; é o caso comum. |
| Bug de código com migration aplicada | rollback de código **e** `python manage.py migrate <app> <numero_inverso>` (só se a migration for reversível) | Verifique se a migration é reversível **antes** de publicar. |
| Migration com efeito destrutivo de dados | **restore do backup** (seção 2.2) | Não há rollback de dados: o backup é a única volta. |
| Vazamento/incidente de segurança | revogue chaves no Vault, rotacione segredos e só então faça o rollback | Segredo primeiro, código depois. |

A imagem de cada versão é identificada pela tag (`HARNESS_VERSION`), então o rollback não
depende de rebuild. Mantenha as imagens antigas no registry: `docker image prune` **não**
deve rodar sem checar a lista de versões em uso.

## 4. Upgrade (procedimento padrão)

Automatizado (preferido — exige backup, mostra o plano de migrations, registra a
versão anterior e confere a versão no health):

```bash
scripts/upgrade.sh --versao 0.3.0 --dry-run    # 1. ver o plano, nada muda
scripts/upgrade.sh --versao 0.3.0              # 2. backup + build + migrate + up + health
scripts/upgrade.sh --rollback                  # 3. volte para a versão anterior
```

Manual, quando o operador precisa intervir entre etapas:

```bash
# 1. leia as notas da release e confirme se há migration
# 2. backup
scripts/backup.sh
# 3. versão alvo
export HARNESS_VERSION=0.3.0
# 4. build da nova imagem
docker compose build app
# 5. migrations (janela única; app parado ou ainda no versão antiga)
docker compose run --rm migrate
# 6. sobe a nova versão
docker compose up -d app celery celery-beat
# 7. verificação (imediata e novamente após 10 min)
curl -s localhost:8000/health/
scripts/smoke_release.sh --skip-build --skip-chat   # migra + health + estáticos
```

### 4.1 Retenção de dados no upgrade

O upgrade **nunca apaga dado de tenant**. O que acontece com cada tipo de dado:

| Dado | Onde | Comportamento no upgrade |
|------|------|--------------------------|
| Tenants, agentes, sessões, faturas, trace, auditoria | PostgreSQL | Preservados; o `migrate` só acrescenta colunas/tabelas. Dump de segurança gerado antes de aplicar. |
| Índice do RAG (EpochDB: vetores + triplas) | volume `epochdb_data` | Preservado pelo tar quiescido (seção 1.1). Se a release_notes indicar mudança de modelo/dimensão, reindexe os documentos — os fontes estão no Postgres; purge por tenant via `POST /purge_tenant` (seção 1.2). |
| Checkpointer LangGraph | `data/langgraph.sqlite3` | Preservado; é estado de execução, pode ser apagado sem perda de dado de negócio (sessões em andamento é que param). |
| Schedule do beat | `data/celerybeat-schedule` | Preservado; o beat o recria se ausente. |
| Configuração BYOK | Vault (externo) | Não é tocado pelo upgrade. Rotacione chaves em procedimento próprio, nunca no deploy. |
| Retenção/anonimização | `observabilidade/compliance.py` | Continua conforme `OBSERVABILIDADE_RETENCAO_TOTAL_DIAS`/`_COMPLETA_DIAS` do ambiente; rode `manage.py compliance_run --dry-run` depois do upgrade para conferir o que seria removido. |

Regras de upgrade:

- **Uma versão por vez**: pule versões intermediárias apenas se as notas de release
  disserem que é seguro (migrations encadeadas pressupõem sequência).
- **Migrations antes do tráfego**: o serviço `migrate` é one-shot e `app`/`celery` só sobem
  com `service_completed_successfully` (T173) — não troque essa ordem.
- **Downgrade de migration só com plano**: se a migration anterior foi publicada, o caminho
  seguro é o restore do backup, não `migrate` para trás.
- **State runtime**: `data/` (epochdb embarcado em dev, checkpointer, schedule do beat) é ignorado no Git e na
  imagem; ao trocar de versão, o volume continua o mesmo. Se a release_notes indicar mudança
  de formato/modelo, reindexe os documentos no EpochDB (o Postgres preserva os
  fontes).

## 5. Checklist de incidente (primeiros 15 minutos)

1. `curl -s localhost:8000/health/` — o app responde? qual versão?
2. `docker compose ps` — quem está `unhealthy`? `docker compose logs --tail=100 <serviço>`.
3. Dado corrompido/exposto? `scripts/backup.sh` antes de qualquer mudança.
4. Decisão: **rollback de código** (rápido, reversível) ou **restore de dados** (lento, necessário).
5. Comunicar o cliente e o DPO quando o incidente envolver dados pessoais (obrigação do art. 48 da LGPD).
6. Registrar: causa, janela de impacto, dados afetados por tenant, ação tomada, verificação.

## 6. Referência rápida

| Ação | Comando |
|------|---------|
| Backup | `scripts/backup.sh` |
| Drill de restore | `scripts/restore_drill.sh` |
| Smoke de release | `scripts/smoke_release.sh` |
| Health/versão | `curl -s localhost:8000/health/` |
| Logs da app | `docker compose logs -f app` |
| Eventos de observabilidade | `docs/compliance.md` + dashboard de auditoria |
| Retenção de dados | `observabilidade/compliance.py::limpar_retidos` (por tenant, com `--dry-run`) |
