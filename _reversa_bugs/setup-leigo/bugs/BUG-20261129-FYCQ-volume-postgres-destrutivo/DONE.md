Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed

O que foi feito:
- scripts/setup_leigo.sh linhas 382-400: removida a recriacao destrutiva do volume PostgreSQL (docker volume rm). Agora apenas verifica se o volume existe e avisa que os dados serao mantidos, fornecendo instrucao de ALTER USER caso a senha precise ser atualizada.

Verificacao:
- bash -n scripts/setup_leigo.sh -> sintaxe valida
- Nao ha mais docker volume rm para postgres_data no script.
