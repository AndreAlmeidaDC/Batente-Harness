# Inspeção — setup_leigo.sh

> Contexto: `setup-leigo`
> Data: 2026-11-29
> Método: leitura linha a linha do script, busca por padrões de risco (chmod 777, destrutivo de volumes, endereços hardcoded de rede, falta de validacao).

## Achados corrigidos

| ID | Severidade | Resumo | Correção |
|----|------------|--------|----------|
| BUG-20261129-PX7T | crítica | `DATABASE_URL` apontava `localhost:5432` no modo full Docker; o Postgres está no serviço `postgres` da rede interna. | Linha 349: mudou para `@postgres:5432`. |
| BUG-20261129-HUOO | alta | `chmod 777 data` expunha arquivos de sandbox e artefatos. | Removido; permissão agora via `init-data` one-shot do Compose. |
| BUG-20261129-FYCQ | alta | Volume PostgreSQL recriado (dados perdidos) a cada execução do setup. | Removida a recriação; volume mantido, instrução de `ALTER USER` fornecida. |

## Achados registrados como dívida (não corrigidos)

| ID | Severidade | Resumo |
|----|------------|--------|
| setup-leigo-perfil-dev-muda-senha | média | No perfil desenvolvimento do modo full, o script sobrescreve `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DEBUG`, `VAULT_MODE`, `SANDBOX_PROVIDER` sem aviso claro ao usuário. |
| setup-leigo-sem-validacao-env-example | baixa | Não valida se `.env.example` existe antes de copiar. |

## Verificações

- `bash -n scripts/setup_leigo.sh` → sintaxe válida.
- Nenhum `chmod 777` restante no script.
- Nenhum `docker volume rm` para `postgres_data` restante.
- `DATABASE_URL` aponta para `postgres:5432` no modo full.
