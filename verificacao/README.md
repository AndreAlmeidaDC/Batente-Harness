# verificacao

> Verificacao de artefatos gerados por agentes (pass/fail + correcao).

**Conecta com:** agente_runtime (sessions), permissoes (security)

---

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
