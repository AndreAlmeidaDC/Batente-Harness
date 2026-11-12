# Passo 1 — Preparar o ambiente

Escolha o tipo de instalação antes de prosseguir.

## Opção A — Modo dev

Use esse caminho se você quer testar a plataforma rapidamente.

Requisitos:
- Python 3.13+
- Git
- `uv`
- terminal

## Opção B — Modo full

Use esse caminho se você quer a stack completa do projeto.

Requisitos:
- Python 3.13+
- Git
- Docker
- `uv`
- terminal

## Clonando o projeto

Se você estiver em outro computador, faça:

```bash
git clone <url-do-repositorio>
cd <nome-do-repositorio>
```

## Git básico

```bash
git status
git pull
git checkout -b minha-branch
```

## Verificações

### Python

```bash
python3 --version
```

### Git

```bash
git --version
```

### Docker (somente full)

```bash
docker --version
```

### uv

```bash
uv --version
```

Se o `uv` não estiver instalado:

```bash
python3 -m pip install --user uv
```

## Recomendação

Para quem está começando, use o modo dev primeiro. Depois pode avançar para o modo full quando sentir necessidade de PostgreSQL, DuckDB e EpochDB (RAG).

## Próximo passo

Vá para [02-instalar-e-configurar.md](02-instalar-e-configurar.md).
