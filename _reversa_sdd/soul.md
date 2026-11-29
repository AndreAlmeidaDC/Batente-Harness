# Alma do projeto — Harness Base PME

> "Alma" = conjunto de regras de negócio confirmadas e invariantes que nenhum agente pode remover ou alterar sem revisão consciente. Código que implementa uma regra da alma NUNCA é morto, mesmo que pareça sem uso estático; é tratado como órfão suspeito.

## Regras confirmadas (R001-R027)

Definidas em `_reversa_sdd/domain.md` (detetive). Resumo:

| ID | Regra | Onde está implementada |
|----|-------|------------------------|
| R001 | Isolamento multi-tenant: toda query/lista escopada por `tenant_id` | `multi_tenant/models.py` (`TenantScopedManager`), `ferramentas/caminhos.py` |
| R002 | Isolamento por departamento na memória agêntica | `memoria_agentica/services/fachada.py` (`namespace_do_escopo`) |
| R003 | Supersessão de memória: novo leva `supersedes`, antigo leva `superseded_by` + `_deleted` | `memoria_agentica/services/epoch_adapter.py` (`supersede`) |
| R004 | Gate de política de IA fail-closed: sem política ativa ⇒ tudo bloqueado | `agente_runtime/grafo/politica_guardrails.py` |
| R005 | `verificar_tool` bloqueia tool sem categoria declarada | `agente_runtime/grafo/politica_guardrails.py` |
| R006 | `verificar_plugin` não levanta `ValueError`: desconhecida bloqueia, máximo inválido cai para `baixo` | `agente_runtime/grafo/politica_guardrails.py` |
| R007 | Sandbox de arquivos: caminho relativo ancorado em `<tenant>/<department>`, `..`/absoluto/symlink bloqueados | `ferramentas/caminhos.py` (`resolver_caminho`) |
| R008 | Execução de código nunca no processo principal: sandbox Docker/VM, fail-closed sem fallback local | `permissoes/sandbox.py` (`SandboxDocker`, `SandboxVM`) |
| R009 | Download de artefato exige autenticação, sessão no escopo do tenant e `is_relative_to` na raiz da sandbox | `interface_no_code/views/sessao.py` (`download_artefato_sessao`) |
| R010 | Anonimização de logs por tenant com retenção configurável | `observabilidade/compliance.py` (`limpar_retidos`) |
| R011 | Retenção por tenant: 7 tabelas (incl. `SessionIO`/`session_io`), `dry_run` obrigatório | `observabilidade/compliance.py` (`limpar_retidos`) |
| R012 | Healthcheck com versão: `GET /health/` → 200 com `status`/`versao` | `harness_base_pme/views.py` |
| R013 | Migrations antes do tráfego: serviço one-shot `migrate` no Compose | `docker-compose.yml` |
| R014 | Só o app publica porta; dados em rede `backend` interna sem egress | `docker-compose.yml` |
| R015 | Estado runtime fora do Git/imagem: `data/` ignorado em `.gitignore` e `.dockerignore` | `.gitignore`, `.dockerignore` |

## Invariantes de não-remoção

- Qualquer código que implemente R001-R015 **não é candidato a prune**, mesmo sem referência estática direta (pode ser alcançado por registro dinâmico, signal, middleware, URL, feature flag ou reflexão).
- Code de testes que cobre isolamento multi-tenant, gate de política de IA, sandbox de arquivos e fail-closed de guardrails **não é removido**.
- Configurações de produção em `harness_base_pme/settings/_producao.py` e `prod.py` são intocáveis sem revisão de segurança.

## Contexto para prune

Somente código que NÃO implementa nenhuma regra acima, NÃO tem referência estática nem entrada dinâmica conhecida, e NÃO está coberto por testes de regressão, pode ser classificado como "morto". Caso contrário: órfão suspeito.
