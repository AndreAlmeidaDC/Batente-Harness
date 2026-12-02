# Investigação — ferramentas_os

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`

## 1. Alternativas avaliadas

### 1.1 Rate limit storage

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Redis (já no Compose) | Compartilhado entre workers, TTL nativo, baixa latência | Requer serviço Redis rodando | ✅ Selecionada |
| Memória local (cache Django) | Sem dependência extra | Não é global em produção multi-processo (gunicorn >1 worker) | ❌ Descartada |
| PostgreSQL | Persistente, transacional | Consumo de conexão DB para dado volátil, latência maior | ❌ Descartada |

### 1.2 UI de aprovação

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| HTMX | Segue padrão `chat_agente.html`, polling AJAX, sem nova dependência | Requer revisão UX com skill `impeccable` | ✅ Selecionada |
| JavaScript puro | Sem dependência | Menos consistente com o legado, mais código customizado | ❌ Descartada |
| Alpine.js | Reativo, leve | Nova dependência no frontend | ❌ Descartada |

### 1.3 Companion app (runtime híbrido)

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Não (aplicar no Django via sandbox) | Boundary de segurança já estabelecido, sem rede extra | Acopla aplicação de mutação ao processo Django | ✅ Selecionada (v1) |
| App separado `companion/` | Isolamento de execução, possível edge/remoto | Superfície de ataque extra, complexidade de deploy | ❌ Descartada (v1), Fase 2 |

## 2. Fontes externas e padrões

| Fonte | Tipo | Contribuição |
|-------|------|--------------|
| OWASP — Path Traversal | Padrão de segurança | Mitigação de path traversal e symlink escape |
| NIST — Least Privilege | Padrão de segurança | Princípio de menor privilégio por tool |
| `_reversa_sdd/ferramentas_os/requirements.md` | SDD do projeto | 16 tools unitárias, sandbox-first, apply-after |
| `_reversa_sdd/ferramentas_os/design.md` | SDD do projeto | `resolver_caminho` blindado, fluxo apply-after, rate limit, backup automático |

## 3. Padrões aplicáveis

- **Allowlist em código**: `ToolBus.permitidas()` impõe allowlist antes de qualquer operação (D003, R021).
- **Sandbox-first**: Agente nunca toca no FS real; mutações passam por simulação → auditoria → aprovação → aplicação.
- **Quarentena**: Soft-delete de 30 dias com `_quarentena/`, reversível via `restaurar_da_quarentena`.
- **Rate limit**: Janela deslizante de 60s, 60 operações/máximo por `(tenant_id, session_id)`.
- **Anti-TOCTOU**: Lock exclusivo por caminho + recálculo de `hash_antes` antes da aplicação.
- **Backup automático**: Cópia do arquivo original retida 7 dias em `_quarentena/_backup/`.

## 4. Perguntas ainda em aberto

Nenhuma. Todas as 3 dúvidas foram resolvidas na sessão de `/reversa-clarify`.
