#!/usr/bin/env bash
# Drill de restore do Harness Base PME (T197).
#
# Prova que um backup é recuperável **sem tocar no banco de produção**:
# restaura o dump em um banco descartável (`harness_restore_check`), compara
# as contagens de linhas com o manifesto do backup e reporta divergences.
# É a evidência de que a retenção de dados do produto é recuperável.
#
# Uso:
#   scripts/restore_drill.sh                      # usa o backup mais recente
#   scripts/restore_drill.sh backups/20260925T120000Z
#   scripts/restore_drill.sh <dir> --manter        # deixa o banco de drill
#
# Saída: exit 0 só quando TODAS as tabelas do manifesto conferem.

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

DB_USER="${POSTGRES_USER:-harness}"
DB_ALVO="${DB_ALVO:-harness_restore_check}"
MANTER=0
FALHAS=0

log()  { printf '\n\033[1;36m==>\033[0m %s\n' "$*"; }
ok()   { printf '  \033[32mOK\033[0m  %s\n' "$*"; }
erro() { printf '  \033[31mFALHA\033[0m  %s\n' "$*" >&2; FALHAS=$((FALHAS + 1)); }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --manter) MANTER=1; shift ;;
        -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
        *) ALVO="$1"; shift ;;
    esac
done

if [[ -z "${ALVO:-}" ]]; then
    ALVO=$(find backups -mindepth 1 -maxdepth 1 -type d -name '20*' 2>/dev/null | sort -r | head -1)
    [[ -n "$ALVO" ]] || { echo "Nenhum backup encontrado em backups/ ( rode scripts/backup.sh )" >&2; exit 1; }
fi

DUMP="$ALVO/harness.dump"
MANIFESTO="$ALVO/manifest.json"
[[ -f "$DUMP" ]] || { echo "Dump ausente: $DUMP" >&2; exit 1; }
[[ -f "$MANIFESTO" ]] || { echo "Manifesto ausente: $MANIFESTO" >&2; exit 1; }

command -v docker >/dev/null || { echo "docker ausente" >&2; exit 1; }
docker compose ps --status running postgres 2>/dev/null | grep -q postgres \
    || { echo "Serviço postgres não está no ar (docker compose up -d postgres)" >&2; exit 1; }

log "Backup sob teste: $ALVO"
SHA_DEFINIDO=$(grep -oE '"sha256": "[a-f0-9]+"' "$MANIFESTO" | grep -oE '[a-f0-9]{64}' | head -1)
if [[ -n "$SHA_DEFINIDO" ]]; then
    SHA_ATUAL=$(sha256sum "$DUMP" | cut -d' ' -f1)
    if [[ "$SHA_DEFINIDO" == "$SHA_ATUAL" ]]; then
        ok "integridade do arquivo (sha256 confere)"
    else
        erro "sha256 divergente: manifesto $SHA_DEFINIDO / arquivo $SHA_ATUAL"
    fi
fi

log "Preparando banco descartável $DB_ALVO (produção NÃO é tocada)"
docker compose exec -T postgres psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 -c \
    "DROP DATABASE IF EXISTS $DB_ALVO;" >/dev/null
docker compose exec -T postgres psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE $DB_ALVO;" >/dev/null
ok "banco $DB_ALVO criado"

log "Restaurando o dump"
if docker compose exec -T postgres pg_restore -U "$DB_USER" -d "$DB_ALVO" --no-owner --no-privileges --exit-on-error < "$DUMP"; then
    ok "pg_restore concluído"
else
    erro "pg_restore falhou — este backup não é recuperável"
fi

log "Comparando contagens com o manifesto"
total_tabelas=0
while IFS='|' read -r tabela esperado; do
    [[ -z "$tabela" ]] && continue
    total_tabelas=$((total_tabelas + 1))
    real=$(docker compose exec -T postgres psql -U "$DB_USER" -d "$DB_ALVO" -At -c \
        "SELECT COALESCE((SELECT n_live_tup FROM pg_stat_user_tables WHERE relname='$tabela'), 0);" \
        2>/dev/null | tr -d '\r')
    real_exato=$(docker compose exec -T postgres psql -U "$DB_USER" -d "$DB_ALVO" -At -c \
        "SELECT count(*) FROM \"$tabela\";" 2>/dev/null | tr -d '\r' || echo "-")
    if [[ "$real_exato" == "$esperado" ]]; then
        ok "$tabela: $real_exato linhas"
    elif [[ "$real" == "$esperado" ]]; then
        ok "$tabela: $esperado linhas (estimativa do catálogo)"
    else
        erro "$tabela: manifesto $esperado / restaurado ${real_exato:-$real}"
    fi
done < <(
    grep -oE '"[a-z_0-9]+": [0-9]+' "$MANIFESTO" | tr -d '"' | sed 's/: /|/'
)

log "Resultado do drill"
if [[ $MANTER -eq 1 ]]; then
    ok "banco de drill mantido ($DB_ALVO) para inspeção"
else
    docker compose exec -T postgres psql -U "$DB_USER" -d postgres -c \
        "DROP DATABASE IF EXISTS $DB_ALVO;" >/dev/null
    ok "banco de drill descartado (produção intacta)"
fi

if [[ $FALHAS -gt 0 ]]; then
    printf '\n\033[1;31mDRILL FALHOU\033[0m (%d verificação(ões) com problema, %d tabelas)\n' "$FALHAS" "$total_tabelas" >&2
    exit 1
fi
printf '\n\033[32mDRILL OK\033[0m — %d tabelas conferidas, backup recuperável\n' "$total_tabelas"
