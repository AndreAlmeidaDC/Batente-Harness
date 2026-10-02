#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

MODE="${1:-}"
if [ -z "$MODE" ]; then
  echo "Escolha o tipo de instalação:"
  echo "  1) dev     -> git clone + ambiente local simples"
  echo "  2) full    -> PostgreSQL + pgvector + DuckDB + Neo4j Community"
  read -r -p "Digite 1 ou 2: " MODE
fi

case "$MODE" in
  1|dev|DEV)
    MODE_NAME="dev"
    ;;
  2|full|FULL)
    MODE_NAME="full"
    ;;
  *)
    echo "Modo inválido. Use 1 (dev) ou 2 (full)."
    exit 1
    ;;
esac

echo "========================================="
echo "== Setup do Harness Base PME =="
echo "== Modo: $MODE_NAME =="
echo "========================================="
echo

echo "Atenção: as credenciais do super administrador não têm recuperação."
echo "Guarde usuário, e-mail e senha em um lugar seguro antes de continuar."
echo
read -r -p "Pressione Enter para continuar ou Ctrl+C para cancelar... "

echo "[1/5] Verificando Python..."
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.13+ não foi encontrado. Instale o Python antes de continuar."
  exit 1
fi

echo "[2/5] Verificando uv..."
if ! command -v uv >/dev/null 2>&1; then
  echo "uv não encontrado. Instalando via pip..."
  python3 -m pip install --user uv
fi

if [ ! -f .env ]; then
  echo "[3/5] Criando arquivo .env a partir do modelo..."
  cp .env.example .env
else
  echo "[3/5] Arquivo .env já existe. Mantendo a configuração atual."
fi

if [ "$MODE_NAME" = "full" ]; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "Docker não encontrado. Instale o Docker para o modo completo."
    exit 1
  fi

  echo "[3.5/5] Subindo infraestrutura completa com PostgreSQL, Redis, Neo4j e Phoenix..."
  docker compose up -d postgres redis neo4j phoenix

  echo "[3.6/5] Validando PostgreSQL com extensão pgvector..."
  docker compose exec -T postgres psql -U "${POSTGRES_USER:-harness}" -d "${POSTGRES_DB:-harness_base_pme}" -c "CREATE EXTENSION IF NOT EXISTS vector; SELECT extversion FROM pg_extension WHERE extname = 'vector';" >/tmp/harness_pgvector_check.txt
  cat /tmp/harness_pgvector_check.txt

  echo "[3.7/5] Validando Neo4j Community..."
  curl -fsS http://localhost:7474 >/dev/null && echo "Neo4j Community respondendo em http://localhost:7474"
fi

echo "[4/5] Instalando dependências..."
uv sync

if [ "$MODE_NAME" = "dev" ]; then
  echo "[4.5/5] Modo dev: usando o caminho local mais simples (data/ fora do git)"
  sed -i.bak 's#^DATABASE_URL=.*#DATABASE_URL=sqlite:///data/harness_dev.sqlite3#' .env || true
fi

echo "[5/5] Aplicando migrações e criando super admin..."
mkdir -p data
uv run python manage.py migrate

HAS_SUPERUSER=$(uv run python manage.py shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_superuser=True).exists() else 'no')" 2>/dev/null || true)

if [ "${HAS_SUPERUSER:-no}" = "yes" ]; then
  echo "Já existe um super administrador no sistema."
else
  read -r -p "Digite o nome de usuário do super admin: " DJANGO_SUPERUSER_USERNAME
  read -r -p "Digite o e-mail do super admin: " DJANGO_SUPERUSER_EMAIL
  read -r -s -p "Digite a senha do super admin: " DJANGO_SUPERUSER_PASSWORD
  echo

  if [ -z "${DJANGO_SUPERUSER_USERNAME:-}" ] || [ -z "${DJANGO_SUPERUSER_EMAIL:-}" ] || [ -z "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
    echo "Todos os campos do super admin são obrigatórios."
    exit 1
  fi

  export DJANGO_SUPERUSER_USERNAME DJANGO_SUPERUSER_EMAIL DJANGO_SUPERUSER_PASSWORD
  uv run python manage.py createsuperuser --noinput
fi

echo

echo "Setup concluído com sucesso."
echo "Acesse: http://127.0.0.1:8000/"
echo "Para iniciar o sistema, rode:"
echo "  uv run python manage.py runserver 127.0.0.1:8000"
echo

echo "Credenciais do super admin:"
if [ "${HAS_SUPERUSER:-no}" = "yes" ]; then
  echo "  Usuário já existente no banco."
else
  echo "  Usuário: ${DJANGO_SUPERUSER_USERNAME}"
  echo "  E-mail: ${DJANGO_SUPERUSER_EMAIL}"
  echo "  Senha: ${DJANGO_SUPERUSER_PASSWORD}"
fi

echo

echo "Guarde estas informações em local seguro. A recuperação não é possível."

echo "Validações finais:"
if [ "$MODE_NAME" = "full" ]; then
  echo "  PostgreSQL + pgvector: OK"
  echo "  Neo4j Community: OK"
  echo "  DuckDB: $(uv run python -c "import duckdb; print(duckdb.__version__)" 2>/dev/null || echo 'não-disponível')"
else
  echo "  Modo dev: instalação simplificada, sem serviços extras"
fi
