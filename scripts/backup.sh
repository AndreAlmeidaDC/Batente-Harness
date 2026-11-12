#!/usr/bin/env bash
# Backup do Harness Base PME (T197).
#
# Sem chave de API e sem porta do Postgres publicada: o dump é feito por
# dentro do container `postgres`, então o mesmo script serve para o deploy
# de produção e para desenvolvimento.
#
# Uso:
#   scripts/backup.sh                      # dump + manifesto + rotação
#   scripts/backup.sh --sem-rotacao        # não apaga dumps antigos
#   scripts/backup.sh --dir /var/backups   # outro destino
#   KEEP_BACKUPS=30 scripts/backup.sh      # manter 30 dumps (padrão 7)
#
# O que entra: PostgreSQL (fonte de verdade do produto).
# O que NÃO entra e por quê: o índice EpochDB tem backup próprio quiescido
# (seção 1.1 de docs/operacao.md) e é reconstruível pelos documentos (rag/);
# a sandbox é efêmera; o checkpointer LangGraph é estado de execução
# (data/ ignorado no Git por T179).

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

BACKUP_DIR="${BACKUP_DIR:-$RAIZ/backups}"
KEEP_BACKUPS="${KEEP_BACKUPS:-7}"
ROTACAO=1
DB_USER="${POSTGRES_USER:-harness}"
DB_NAME="${POSTGRES_DB:-harness_base_pme}"
VERSAO_APP="${HARNESS_VERSION:-$(grep -m1 '^version' pyproject.toml | tr -d '" ' | cut -d= -f2)}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --sem-rotacao) ROTACAO=0; shift ;;
        --dir) BACKUP_DIR="$2"; shift 2 ;;
        -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
        *) echo "opção desconhecida: $1" >&2; exit 2 ;;
    esac
done

log() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
erro() { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null || erro "docker ausente"
docker compose version >/dev/null 2>&1 || erro "docker compose v2 ausente"
docker compose ps --status running postgres 2>/dev/null | grep -q postgres \
    || erro "serviço postgres não está no ar (docker compose up -d postgres)"

TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
DESTINO="$BACKUP_DIR/$TIMESTAMP"
mkdir -p "$DESTINO"

log "Dump do PostgreSQL ($DB_NAME) em $DESTINO"
docker compose exec -T postgres \
    pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc --no-owner --no-privileges \
    > "$DESTINO/harness.dump"
[[ -s "$DESTINO/harness.dump" ]] || erro "dump vazio — abortando (não sobrescrever último backup bom)"

SHA=$(sha256sum "$DESTINO/harness.dump" | cut -d' ' -f1)
TAMANHO=$(du -h "$DESTINO/harness.dump" | cut -f1)
PG_VERSION=$(docker compose exec -T postgres postgres --version | tr -d '\r')

log "Contagens por tabela (para o drill de restore)"
{
    printf '{\n'
    printf '  "gerado_em": "%s",\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf '  "versao_app": "%s",\n' "$VERSAO_APP"
    printf '  "banco": "%s",\n' "$DB_NAME"
    printf '  "pg_version": "%s",\n' "$PG_VERSION"
    printf '  "formato": "pg_dump custom (-Fc)",\n'
    printf '  "tamanho": "%s",\n' "$TAMANHO"
    printf '  "sha256": "%s",\n' "$SHA"
    printf '  "tabelas": {\n'
    primeiro=1
    while IFS='|' read -r tabela contagem; do
        [[ -z "$tabela" ]] && continue
        [[ $primeiro -eq 0 ]] && printf ',\n'
        printf '    "%s": %s' "$tabela" "$contagem"
        primeiro=0
    done < <(
        # Contagem EXATA por tabela (n_live_tup do catálogo é estimativa e
        # invalidaria o drill de restore). Backup é operação rara: o custo de
        # um count(*) por tabela é irrelevante frente à garantia.
        docker compose exec -T postgres psql -U "$DB_USER" -d "$DB_NAME" -At -c "
            SELECT quote_ident(tablename) || '|' ||
                   (xpath('/row/c/text()', query_to_xml(
                       format('SELECT count(*) AS c FROM %I.%I', schemaname, tablename),
                       false, true, '')))[1]::text::bigint
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename;"
    )
    printf '\n  }\n}\n'
} > "$DESTINO/manifest.json"

log "Manifesto gravado"
cat "$DESTINO/manifest.json"

if [[ $ROTACAO -eq 1 ]]; then
    log "Rotação: mantendo os $KEEP_BACKUPS dumps mais recentes em $BACKUP_DIR"
    mapfile -t antigos < <(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '20*' | sort -r)
    if [[ ${#antigos[@]} -gt $KEEP_BACKUPS ]]; then
        for alvo in "${antigos[@]:$KEEP_BACKUPS}"; do
            log "Removendo dump antigo: $(basename "$alvo")"
            rm -rf "$alvo"
        done
    fi
fi

log "Backup concluído: $DESTINO"
echo "Restaure com: scripts/restore_drill.sh $DESTINO   (drill, não toca em produção)"
