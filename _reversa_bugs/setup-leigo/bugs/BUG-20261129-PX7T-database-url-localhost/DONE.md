Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed

O que foi feito:
- scripts/setup_leigo.sh linha 349: DATABASE_URL mudado de @localhost:5432 para @postgres:5432 no modo full desenvolvimento, para apontar ao serviço PostgreSQL da rede interna do Docker Compose.

Verificacao:
- bash -n scripts/setup_leigo.sh -> sintaxe valida
- A linha agora le: DATABASE_URL=postgresql://${POSTGRES_USER:-harness}:$_dbpass_full@postgres:5432/${POSTGRES_DB:-harness_base_pme}
