# verificacao

> Verificação de artefatos gerados por agentes (pass/fail + correção). Gates de qualidade antes de aceitar saídas do LLM.

**Conecta com:** agente_runtime (sessions), permissoes (security)

**Segurança e governança:**
- Verificação de artefatos antes de aceitar saídas do agente
- Até 3 ciclos de correção automática
- VerificationResult imutável para auditoria
- Evento de segurança se falhar após ciclos

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita validação e correção de artefatos.

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Modelos

### VerificationResult

Resultado da verificacao de um artefato.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `turn` | PositiveInt | Turno |
| `artifact_type` | CharField | Tipo do artefato |
| `artifact_ref` | CharField | Referencia do artefato |
| `status` | Choice | pass / fail |
| `details` | JSONField | Detalhes |
| `correction_cycles` | PositiveInt | Ciclos de correcao |

---

## Fluxo de Verificacao

```
Agente gera artefato
        │
        ▼
┌───────────────┐
│  Verificacao  │
└───────┬───────┘
        │
   ┌────┴────┐
   │         │
pass       fail
   │         │
   ▼         ▼
 Aceito   Correcao automatica
              │
              ▼
         Re-gera artefato
              │
              ▼
         Verifica novamente
              │
              ▼
         (max 3 ciclos)
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session -> VerificationResult |
| permissoes | SecurityEvent (se falhar apos ciclos) |
| auditoria | TraceEvent (tipo: verificacao) |

---

## Testes

```powershell
uv run python -m pytest verificacao/tests/ -v
```
