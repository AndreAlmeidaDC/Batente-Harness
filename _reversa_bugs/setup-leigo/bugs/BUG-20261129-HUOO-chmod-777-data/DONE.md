Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed

O que foi feito:
- scripts/setup_leigo.sh linhas 398-404: substituido chmod 777 data por apenas mkdir -p data, com comentario explicando que a permissao de escrita no usuario nao-root e garantida pelo servico init-data one-shot do docker-compose.yml.

Verificacao:
- bash -n scripts/setup_leigo.sh -> sintaxe valida
- Nao ha mais chmod 777 no script.
