# Requirements: ferramentas_os — Tools de Manipulação de Arquivos do SO

> Identificador: `010-ferramentas-os`
> Data: `2026-11-17`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

Conjunto de 16 tools unitárias (categoria `os_arquivo`) que permite agentes manipularem arquivos do sistema operacional de forma segura, auditável e controlável. Cada tool faz uma única ação (leitura, escrita, exclusão com quarentena, organização), com allowlist granular, gate de aprovação por ação e sandbox-first/apply-after — o agente nunca toca no FS real diretamente.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/architecture.md#C4 Componentes — agente_runtime` | `ferramentas.py` é núcleo compartilhado de tool mounting | 🟢 |
| `_reversa_sdd/domain.md#ToolBus e Allowlist` | R021: `ToolBus.permitidas()` impõe allowlist em código — prompt sugere, código impõe | 🟢 |
| `_reversa_sdd/domain.md#Separação de Camadas` | A003: `ferramentas` = ToolBus + tools built-in/nativas/determinísticas | 🟢 |
| `_reversa_sdd/domain.md#Princípios de Design` | D003: "Código impõe, Prompt sugere" — allowlist, gates, aprovação em código | 🟢 |
| `_reversa_sdd/domain.md#Multi-Tenancy Rigoroso` | R001: Todo dado pertence a um `Tenant` — isolamento físico e lógico obrigatório | 🟢 |
| `_reversa_sdd/inventory.md#Módulos` | `ferramentas/` é app Django existente no inventário | 🟢 |
| `_reversa_sdd/ferramentas_os/requirements.md#Visão Geral` | 16 tools unitárias, sem execução de código/shell, sandbox-first | 🟡 |
| `_reversa_sdd/ferramentas_os/design.md#resolver_caminho` | Validação de caminhos contra `RaizAutorizada` com `.resolve()` e `is_relative_to` | 🟡 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Agente de IA | Manipular arquivos do SO em nome do usuário | Listar diretório, ler texto, escrever arquivo com aprovação |
| Supervisor do tenant | Controlar onde o agente pode operar | Cadastrar `RaizAutorizada` por tenant/department, revisar pacotes de mudanças |
| Usuário final | Aprovar ou rejeitar operações destrutivas | Receber card inline ou modal destrutivo, aprovar/rejeitar |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** Toda tool `os_arquivo` resolve caminho contra `RaizAutorizada` ativa do tenant — caminhos arbitrários são rejeitados 🟢
   - Origem no legado: `_reversa_sdd/domain.md#R001` (isolamento por tenant)
   - Tipo: nova
2. **RN-02:** Leitura não requer aprovação; escrita, exclusão e organização requerem aprovação humana 🟢
   - Origem no legado: `_reversa_sdd/domain.md#R006` (ações mutáveis exigem aprovação)
   - Tipo: nova
3. **RN-03:** Exclusão move para quarentena `_quarentena/` (soft-delete, 30 dias) — nunca apaga de fato 🟢
   - Origem no legado: `_reversa_sdd/ferramentas_os/requirements.md#Regras de Negócio`
   - Tipo: nova
4. **RN-04:** Sem execução de código/shell — fora do escopo da categoria `os_arquivo` 🟢
   - Origem no legado: `_reversa_sdd/ferramentas_os/requirements.md#Regras de Negócio`
   - Tipo: nova
5. **RN-05:** Rate limit de 60 operações/minuto por `(tenant_id, session_id)`, excedido ⇒ `PermissaoNegada` + `SecurityEvent` 🟡
   - Origem no legado: `_reversa_sdd/ferramentas_os/design.md#Fluxo Sandbox-First`
   - Tipo: nova
6. **RN-06:** Aplicação de mutação requer lock exclusivo no caminho + verificação atômica de `hash_antes` (anti-TOCTOU) 🟡
   - Origem no legado: `_reversa_sdd/ferramentas_os/design.md#Fluxo Sandbox-First`
   - Tipo: nova
7. **RN-07:** Backup automático do arquivo original antes de escrita/edição/exclusão, retido 7 dias em `_quarentena/_backup/` 🟡
   - Origem no legado: `_reversa_sdd/ferramentas_os/design.md#Regras adicionais`
   - Tipo: nova
8. **RN-08:** Sem política de IA ativa ⇒ todas as tools `os_arquivo` bloqueadas (fail-closed) 🟢
   - Origem no legado: `_reversa_sdd/ferramentas_os/requirements.md#Regras de Negócio`
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Criar modelo `RaizAutorizada` (tenant, department, caminho_absoluto, modo, limites) | Must | `makemigrations --check` limpo | 🟢 |
| RF-02 | Estender `resolver_caminho()` para validar contra `RaizAutorizada` (blindado contra traversal e symlink) | Must | Path fora das raízes ⇒ `CaminhoBloqueado` | 🟡 |
| RF-03 | Criar modelos `PacoteMudancas`, `OperacaoArquivo`, `FileOperationLog` (com `tenant_id` direto) | Must | `makemigrations --check` limpo | 🟢 |
| RF-04 | Criar decorator `@com_caminhos` estendido (modo leitura/escrita) | Must | Decorator resolve paths e verifica modo | 🟡 |
| RF-05 | Implementar 5 tools de leitura (`listar_diretorio`, `info_arquivo`, `ler_texto`, `calcular_hash`, `encontrar_duplicatas`) | Must | 5 tools registradas no ToolBus, testes passam | 🟡 |
| RF-06 | Implementar 6 tools de escrita (`criar_pasta`, `escrever_arquivo`, `editar_arquivo`, `copiar_arquivo`, `mover_arquivo`, `renomear_arquivo`) com `requer_aprovacao=True` | Must | 6 tools registradas, testes passam | 🟡 |
| RF-07 | Implementar 3 tools de exclusão (`excluir_arquivo`, `excluir_pasta_vazia`, `restaurar_da_quarentena`) com quarentena | Must | 3 tools registradas, quarentena funcional, testes passam | 🟡 |
| RF-08 | Implementar 2 tools de organização (`organizar_por_extensao`, `limpar_temporarios`) | Should | 2 tools registradas, testes passam | 🟡 |
| RF-09 | UI de raízes autorizadas (CRUD por tenant/department) | Must | UI funcional, políticas integradas | 🟡 |
| RF-10 | Card de aprovação inline no chat + modal de ação destrutiva | Must | [Aprovar] [Rejeitar] [Ver conteúdo] / [Aprovar] [Cancelar] [Ver diff] | 🟡 |
| RF-11 | Política de IA: seção "Ferramentas de sistema de arquivos" — sem política ativa ⇒ tools bloqueadas | Must | Gate fail-closed integrado a `politica_guardrails.py` | 🟢 |
| RF-12 | Rate limit por sessão (60 op/min) + lock exclusivo por caminho + backup automático | Should | `PermissaoNegada` + `SecurityEvent` ao exceder; anti-TOCTOU funciona | 🟡 |
| RF-13 | Integrar quarentena com `observabilidade.compliance.limpar_retidos()` após 30 dias | Should | Limpeza automática funciona | 🟡 |
| RF-14 | Direito ao esquecimento: exclusão permanente da quarentena | Should | Endpoint de exclusão permanente disponível | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Segurança | Path traversal e symlink escape bloqueados | `resolver_caminho` com `.resolve()` + `is_relative_to(raiz)` | 🟢 |
| Segurança | Sem execução de código/shell | Categoria `os_arquivo` não inclui tools de shell | 🟢 |
| Segurança | Isolamento multi-tenant | `RaizAutorizada` por tenant; `tenant_id` desnormalizado em `FileOperationLog` | 🟢 |
| Desempenho | Rate limit 60 op/min por sessão | Janela deslizante de 60s, configurável por tenant | 🟡 |
| Observabilidade | Auditoria de todas operações via `SecurityEvent` + `FileOperationLog` | `permissoes` app já existe | 🟡 |
| Compliance | Quarentena limpa automaticamente após 30 dias | `limpar_retidos()` estendido | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Listar diretório dentro da raiz autorizada
  Dado um tenant com raiz autorizada ativa
  Quando o agente chama `listar_diretorio` com caminho válido
  Então o sistema retorna lista de arquivos dentro da raiz

Cenário: Path traversal é bloqueado
  Dado um agent com raiz autorizada em /sandbox/tenant
  Quando o agente chama tool com caminho contendo `../`
  Então o sistema levanta `CaminhoBloqueado` e não toca no FS

Cenário: Escrita requer aprovação humana
  Dado um agente chama `escrever_arquivo` com conteúdo
  Então o sistema gera `PacoteMudancas` status `pronto` e aguarda aprovação
  E não escreve no FS real antes da aprovação

Cenário: Exclusão vai para quarentena (soft-delete)
  Dado um arquivo dentro da raiz autorizada
  Quando o agente chama `excluir_arquivo`
  Então o arquivo é movido para `_quarentena/<timestamp>/`
  E não é apagado definitivamente

Cenário: TOCTOU detectado na aplicação
  Dado um `PacoteMudancas` aprovado com `hash_antes`
  Quando o arquivo é modificado entre aprovação e aplicação
  Então a aplicação aborta, libera lock, status = `falhou`

Cenário: Sem política de IA ativa ⇒ tools bloqueadas
  Dado um tenant sem política de IA ativa
  Quando o agente tenta chamar qualquer tool `os_arquivo`
  Então a operação é bloqueada (fail-closed)
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 a RF-04 (fundação) | Must | Pré-requisito de todas as tools |
| RF-05 (5 tools de leitura) | Must | Desbloqueia autonomia de exploração |
| RF-06 (6 tools de escrita) | Must | Core da manipulação de arquivos |
| RF-07 (3 tools de exclusão + quarentena) | Must | Exclusão segura e reversível |
| RF-08 (2 tools de organização) | Should | Automação de organização |
| RF-09 a RF-11 (UI + política) | Must | Controle pela empresa e gate de segurança |
| RF-12 (rate limit + lock + backup) | Should | Previne loop destrutivo e TOCTOU |
| RF-13 a RF-14 (compliance) | Should | Retenção e esquecimento LGPD |

## 9. Esclarecimentos

### Sessão 2026-11-17

- **Q:** Rate limit por sessão — onde é armazenado o contador?
  **R:** Redis (já disponível no `docker-compose.yml`, compartilhado entre workers Celery/gunicorn, janela deslizante com TTL automático). Memória local foi rejeitada porque não seria global em produção multi-processo; PostgreSQL foi rejeitado por latência e consumo de conexão DB para dado volátil.
- **Q:** UI de aprovação (card inline + modal destrutivo) — qual tecnologia de frontend?
  **R:** HTMX, seguindo o padrão existente do `chat_agente.html` (polling AJAX). A skill `impeccable` pode ser usada para revisar a UX do card inline e modal destrutivo, garantindo consistência visual e acessibilidade com o restante da interface.
- **Q:** "Companion app" (runtime híbrido) — escopo para a v1?
  **R:** Não na v1. As mutações são aplicadas diretamente no servidor Django através da sandbox existente (`permissoes/sandbox.py` — Docker/microVM com endurecimento, allowlist, auditoria), mantendo tudo dentro do boundary de segurança já estabelecido. Um app separado aumentaria superfície de ataque (rede entre serviços, autenticação extra) e complexidade de deploy. Companion app só faz sentido em Fase 2 se houver necessidade de execução em edge/remoto.

## 10. Lacunas

> Nenhuma lacuna pendente. Todas as dúvidas da sessão de esclarecimento foram resolvidas.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-requirements` ancorada em `_reversa_sdd/ferramentas_os/` (blindado) | reversa |
| 2026-11-17 | Resolução de 3 dúvidas via `/reversa-clarify` (rate limit → Redis; UI → HTMX + impeccable; companion app → não na v1) | reversa |
