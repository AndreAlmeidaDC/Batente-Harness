# Harness Base PME - Dockerfile
# Multi-stage build para produção

# ── Stage 1: Builder ──────────────────────────────────────────────
FROM python:3.13-slim AS builder

# Evita prompts interativos
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Instala dependências do sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instala uv para gerenciamento de dependências
RUN pip install uv

# Cria diretório de trabalho
WORKDIR /app

# Copia arquivos de dependência
COPY pyproject.toml uv.lock ./

# Instala dependências
RUN uv sync --frozen --no-dev --no-install-project

# ── Stage 2: Runtime ──────────────────────────────────────────────
FROM python:3.13-slim AS runtime

# Evita prompts interativos
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=harness_base_pme.settings.prod \
    PYTHONPATH=/app \
    PATH="/app/.venv/bin:$PATH"

# Instala dependências de runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Cria usuário não-root
RUN groupadd -r harness && useradd -r -g harness -d /app -s /sbin/nologin harness

# Cria diretório de trabalho
WORKDIR /app

# Copia dependências do builder
COPY --from=builder /app/.venv /app/.venv

# Copia código da aplicação
COPY . .

# Coleta estáticos
RUN python manage.py collectstatic --noinput 2>/dev/null || true

# Ajusta permissões
RUN chown -R harness:harness /app

# Usuário não-root
USER harness

# Porta da aplicação
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health/ || exit 1

# Comando padrão
CMD ["gunicorn", "harness_base_pme.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--threads", "2", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
