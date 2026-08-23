# Interface: Sandbox

> Identificador: `001-harness-base-mvp`
> Contrato externo para provisionamento e destruição de ambientes de execução descartáveis.

## Objetivo

🟡 Executar código/scripts gerados pelos agentes em ambiente isolado e descartável (zero-trust), desacoplado do servidor Django.

## Provedores

| Provedor | Uso | Provisionamento |
|----------|-----|-----------------|
| Docker | dev | container isolado com imagem base pronta |
| E2B | prod (flag) | microVM efêmera autodestruída |
| Daytona | prod (alternativa) | microVM efêmera |

## Operações

```
provision(session_id) -> instance_id
run_command(instance_id, command, timeout=30s) -> stdout, stderr, exit_code
read_file(instance_id, path) -> bytes
write_file(instance_id, path, content)
destroy(instance_id)
```

## Restrições impostas

- 🟡 Sem rede outbound (exceto domínios na allowlist de egress).
- 🟡 Sem acesso ao host (volumes isolados).
- 🟡 Timeout de execução por comando.
- 🟡 Sem segredos no filesystem.

## Erros

| Situação | Tratamento |
|----------|-----------|
| Provisionamento falha | Sessão não inicia; retry com backoff |
| Timeout de comando | Processo encerrado; erro devolvido ao modelo |
| Destroy falha | Job de limpeza de vazamento; alerta |
| Egress bloqueado | Conexão negada; violação auditada |

## Idempotência

🟡 destroy em instância já destruída é no-op (retorna sucesso).