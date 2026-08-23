# Interface: Vault (Segredos)

> Identificador: `001-harness-base-mvp`
> Contrato externo para armazenamento seguro de chaves BYOK e da plataforma.

## Objetivo

🟡 Persistir e ler chaves de API como referências seguras, nunca em texto claro no banco, contexto ou sandbox.

## Modos

| Modo | Uso |
|------|-----|
| mock (dev) | Armazenamento local criptografado em arquivo .env/estado local |
| HashiCorp Vault (prod) | API do Vault com tokens e políticas de acesso |
| AWS Secrets Manager (alternativa) | via adaptador |

## Operações

```
set_secret(tenant_id, provider, api_key) -> vault_ref
get_secret(vault_ref) -> api_key        // apenas no host Django
rotate_secret(vault_ref, new_key)
revoke_secret(vault_ref)
```

## Invariantes

- 🟡 A chave nunca é registrada em logs.
- 🟡 A chave nunca é passada ao contexto do agente nem ao filesystem da sandbox.
- 🟡 A chave é injetada apenas na camada de transporte HTTP do roteador.
- 🟡 Acesso auditado (quem/quando/por quê).

## Erros

| Situação | Tratamento |
|----------|-----------|
| Vault indisponível | Roteamento BYOK falha com erro claro; sessão não inicia para BYOK |
| Referência inválida | Erro de config; alerta ao admin |
| Permissão negada | Erro de acesso; auditoria |

## Idempotência

🟡 set_secret com a mesma referência sobrescreve; leitura é idempotente.