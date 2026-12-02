# Setup rápido para leigos

Esta pasta reúne o onboarding facilitado do projeto para quem quer instalar e rodar a aplicação sem se perder em detalhes técnicos.

## Objetivo

- facilitar a instalação em poucos passos
- separar o caminho simples do caminho completo
- garantir que o usuário saiba quais serviços são necessários
- evitar bloqueios por credenciais perdidas do super admin

## Dois caminhos de instalação

### 1) Modo dev (simples)

Para quem quer começar rápido com o projeto localmente.

- Python 3.13+
- `uv`
- SQLite local
- foco em rodar a aplicação e testar o fluxo

### 2) Modo full (completo)

Para quem quer usar a stack completa do projeto.

- PostgreSQL
- Redis
- EpochDB (banco único do RAG)
- DuckDB
- Docker

> Este é o melhor caminho para ambiente real de desenvolvimento com dados, grafos e análise.

## Clonando o projeto

Para instalar em qualquer computador ou ambiente:

```bash
git clone <url-do-repositorio>
cd <nome-do-repositorio>
```

Exemplo:

```bash
git clone https://github.com/seu-usuario/harness-pme.git
cd harness-pme
```

## Fluxo recomendado

- Se for testar rápido: use o modo dev
- Se for usar todos os recursos: use o modo full
- Se for seguir do zero em outro computador: use `git clone` e depois o setup do projeto

## Estrutura desta pasta

- [01-prerequisitos.md](01-prerequisitos.md) — verifique o ambiente
- [02-instalar-e-configurar.md](02-instalar-e-configurar.md) — instale e prepare a app
- [03-iniciar-aplicacao.md](03-iniciar-aplicacao.md) — rode o sistema e acesse a interface
- [04-sistemas-operacionais.md](04-sistemas-operacionais.md) — Windows, macOS e Linux

## Resumo em 3 passos

### Passo 1 — Preparar ambiente
- verificar Python 3.13+, Git e Docker
- escolher o modo: dev ou full

### Passo 2 — Instalar dependências e preparar banco
- rodar `uv sync`
- criar o `.env` (a partir de `.env.example`)
- aplicar migrações: `uv run python manage.py migrate`
- criar super admin: `uv run python manage.py createsuperuser`
- (opcional, somente dev) criar dados demo: `uv run python manage.py seed_demo`

> **Versão 1 — Divulgação (tudo completo):** o super admin é o primeiro usuário com acesso total ao ambiente. Em produção (`DEBUG=False`) gere uma `DJANGO_SECRET_KEY` real, use PostgreSQL (não SQLite), `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O `seed_demo` recusa rodar em produção — não cria a credencial `demo` / `admin123` fora do desenvolvimento.

### Passo 3 — Iniciar a aplicação
- iniciar Django: `uv run python manage.py runserver 127.0.0.1:8000`
- acessar a interface local: http://127.0.0.1:8000/
- fazer login com o super admin guardado
- acessar direitos do titular (LGPD): http://127.0.0.1:8000/compresa/

## Próximo passo

Comece pelo [01-prerequisitos.md](01-prerequisitos.md).
