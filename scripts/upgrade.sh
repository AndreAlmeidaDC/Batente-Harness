#!/usr/bin/env bash
# Upgrade de release do Harness Base PME (T198).
#
# Executa a sequência documentada em docs/operacao.md e deixa a decisão de
# reversão explícita: antes de qualquer escrita, registra a versão anterior
# (para `--rollback`), mostra o plano de migrations e **exige backup**.
#
# Uso:
#   scripts/upgrade.sh --versao 0.3.0              # upgrade completo
#   scripts/upgrade.sh --versao 0.3.0 --dry-run    # só mostra o plano
#   scripts/upgrade.sh --rollback                  # volta para a anterior
#   scripts/upgrade.sh --rollback --versao 0.2.0    # volta para uma versão específica
#   scripts/upgrade.sh --versao 0.3.0 --sem-backup  # só para ambientes efêmeros (teste)
#
# Garantias: `data/` (chroma, checkpointer, schedule do beat) **nunca** é
# apagado pelo upgrade; a retenção de dados (observabilidade) segue a
# configuração do ambiente; o rollback é troca de tag, não reescrita de código.

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

ESTADO="$RAIZ/.upgrade-estado"
ALVO=""
DRY_RUN=0
ROLLBACK=0
SEM_BACKUP=0

log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32mOK\033[0m  %s\n' "$*"; }
aviso() { printf '  \033[1;33mAVISO\033[0m  %s\n' "$*"; }
erro() { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --versao) ALVO="$2"; shift 2 ;;
        --dry-run) DRY_RUN=1; shift ;;
        --rollback) ROLLBACK=1; shift ;;
        --sem-backup) SEM_BACKUP=1; shift ;;
        -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
        *) erro "opção desconhecida: $1" ;;
    esac
done

# ── Preflight ──────────────────────────────────────────────────────────
command -v docker >/dev/null || erro "docker ausente"
docker compose version >/dev/null 2>&1 || erro "docker compose v2 ausente"
[[ -f .env ]] || erro ".env ausente (cp .env.example .env e ajuste para produção)"

versao_app() { grep -m1 '^version' pyproject.toml | tr -d '" ' | cut -d= -f2; }
versao_declarada() { grep -m1 '^HARNESS_VERSION=' .env | cut -d= -f2 | tr -d '[:space:]'; }
versao_anterior() { [[ -f "$ESTADO" ]] && cat "$ESTADO" || echo ""; }

if [[ $ROLLBACK -eq 1 ]]; then
    ALVO="${ALVO:-$(versao_anterior)}"
    [[ -n "$ALVO" ]] || erro "sem versão anterior registrada ($ESTADO) e sem --versao explícita"
    log "Rollback para a versão $ALVO"
elif [[ -z "$ALVO" ]]; then
    erro "informe --versao X.Y.Z (ou use --rollback)"
fi

VERSAO_DEPLOY=$(versao_declarada)
if [[ -z "$VERSAO_DEPLOY" ]]; then
    aviso "HARNESS_VERSION ausente do .env; usando 'latest' (rollback fica impreciso)"
    VERSAO_DEPLOY="latest"
fi

log "Contexto do upgrade"
ok "versão alvo:            $ALVO"
ok "versão no .env:         $VERSAO_DEPLOY"
ok "versão do pyproject:    $(versao_app)"
ok "versão anterior:        $(versao_anterior || echo '(não registrada)')"
if [[ "$ALVO" == "latest" ]]; then
    aviso "alvo 'latest' não é reversível por tag: prefira uma versão explícita"
fi

# ── 1. Plano de migrations ─────────────────────────────────────────────
if docker compose ps --status running app 2>/dev/null | grep -q app; then
    log "Plano de migrations da versão em produção"
    plano=$(docker compose exec -T app python manage.py migrate --plan 2>&1 | tr -d '\r' || true)
    if grep -qiE "error|traceback" <<<"$plano"; then
        erro "manage.py migrate --plan falhou: $(tail -2 <<<"$plano")"
    fi
    pendentes=$(grep -cE "^\s+\[[ X]\] [a-z]" <<<"$plano" || echo 0)
    if grep -q "No planned migration operations" <<<"$plano"; then
        ok "nenhuma migration pendente"
    else
        ok "$pendentes migration(s) planejada(s):"
        grep -E "^\s+\[[ X]\] [a-z]" <<<"$plano" | sed 's/^/       /' || true
    fi
else
    aviso "app não está no ar: plano de migrations será avaliado no serviço migrate"
fi

if [[ $DRY_RUN -eq 1 ]]; then
    log "Dry-run: nenhuma alteração feita"
    cat <<EOF
Próximos passos (quando rodar sem --dry-run):
  1. scripts/backup.sh                 # backup obrigatório
  2. HARNESS_VERSION=$ALVO docker compose build app
  3. docker compose run --rm migrate   # janela única, antes do tráfego
  4. HARNESS_VERSION=$ALVO docker compose up -d app celery celery-beat
  5. curl -s http://127.0.0.1:8000/health/
  6. (se algo der errado) scripts/upgrade.sh --rollback
EOF
    exit 0
fi

# ── 2. Backup obrigatório ─────────────────────────────────────────────
if [[ $SEM_BACKUP -eq 1 ]]; then
    aviso "--sem-backup: apenas para ambiente efêmero de teste"
else
    log "Backup antes de qualquer escrita"
    scripts/backup.sh >/dev/null || erro "backup falhou — upgrade abortado"
    ok "backup concluído"
fi

# ── 3. Estado da versão anterior (para rollback) ─────────────────────
printf '%s' "$VERSAO_DEPLOY" > "$ESTADO"
ok "versão anterior registrada em .upgrade-estado ($VERSAO_DEPLOY)"

# ── 4. Build da versão alvo ───────────────────────────────────────────
log "Build da imagem $ALVO"
HARNESS_VERSION="$ALVO" docker compose build app || erro "build falhou — nada foi migrado"
ok "imagem harness-base-pme:$ALVO construída"

# ── 5. Migrations (janela única) ──────────────────────────────────────
log "Migrations"
HARNESS_VERSION="$ALVO" docker compose run --rm -T migrate || erro "migrate falhou — o app NÃO foi reiniciado (sistema segue na versão anterior)"
ok "migrations aplicadas"

# ── 6. Subir a nova versão ────────────────────────────────────────────
log "Subindo a nova versão"
HARNESS_VERSION="$ALVO" docker compose up -d app celery celery-beat >/dev/null
ok "app, worker e beat no ar"

# ── 7. Verificação ────────────────────────────────────────────────────
log "Verificação do health (com versão)"
saude=0
for _ in $(seq 1 40); do
    corpo=$(curl -fsS http://127.0.0.1:8000/health/ 2>/dev/null || true)
    if grep -q '"status": *"ok"' <<<"$corpo"; then saude=1; break; fi
    sleep 3
done
if [[ $saude -eq 0 ]]; then
    erro "health não ficou ok após o upgrade — faça rollback: scripts/upgrade.sh --rollback"
fi
ok "health ok: $corpo"

versao_reportada=$(grep -oE '"versao": *"[a-zA-Z0-9._-]+"' <<<"$corpo" | grep -oE '[a-zA-Z0-9._-]+"$' | tr -d '"')
if [[ "$versao_reportada" == "$ALVO" ]]; then
    ok "versão em execução confere com o alvo ($ALVO)"
elif [[ -n "$versao_reportada" && "$versao_reportada" != "$ALVO" ]]; then
    aviso "app reporta versão '$versao_reportada' e o alvo era '$ALVO' (rebuild pendente?)"
fi

log "Upgrade concluído"
cat <<EOF
Próximos passos recomendados:
  - reobserve por 10 min: docker compose logs -f app
  - rode o smoke: scripts/smoke_release.sh --skip-build
  - retenção/cleanup: docs/operacao.md
  - em problema: scripts/upgrade.sh --rollback
EOF
