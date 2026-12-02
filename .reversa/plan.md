# Plano de Exploração — Harness_Base_PME	

> Criado pelo Reversa em 2026-08-19
> Marque cada tarefa com ✅ quando concluída.
> Você pode editar este plano antes de iniciar: adicione, remova ou reordene tarefas conforme necessário.

---

## Fase 1: Reconhecimento 🔍

- [ ] **Scout** — Mapeamento de estrutura de pastas e tecnologias
- [ ] **Scout** — Análise de dependências e gerenciadores de pacotes
- [ ] **Scout** — Identificação de entry points, CI/CD e configurações

## Decisão de organização das specs 🗂️

> Entre o Scout e o Arqueólogo, o Reversa pergunta como você quer organizar as specs (por módulo, caso de uso, endpoint, híbrida, por features ou customizada). A escolha fica persistida em `.reversa/config.toml` na seção `[specs]` e não será reperguntada em execuções futuras. Para reapresentar o menu, remova manualmente a seção.

## Fase 2: Escavação 🏗️

> O Reversa preenche esta seção com os módulos reais após o Scout concluir o reconhecimento.

- [ ] **Arqueólogo** — Análise dos módulos identificados pelo Scout

## Fase 3: Interpretação 🧠

- [x] **Detetive** — Arqueologia Git e ADRs retroativos ✅ (ADR-001, ADR-002, ADR-003 em `_reversa_sdd/adrs/`)
- [x] **Detetive** — Regras de negócio implícitas e máquinas de estado ✅ (`_reversa_sdd/state-machines.md`)
- [x] **Detetive** — Matriz de permissões (RBAC/ACL) ✅ (`_reversa_sdd/permissions.md`)
- [x] **Arquiteto** — Diagramas C4 (Contexto, Containers, Componentes) ✅ (`c4-context.md`, `c4-containers.md`, `c4-components.md`)
- [x] **Arquiteto** — ERD completo e integrações externas ✅ (`erd-complete.md`)
- [x] **Arquiteto** — Spec Impact Matrix ✅ (`traceability/spec-impact-matrix.md`)

## Fase 4: Geração 📝

- [x] **Redator** — Specs SDD por componente ✅ (19 units, 57 arquivos canônicos: requirements.md, design.md, tasks.md)
- [x] **Redator** — OpenAPI (se aplicável) ✅ (`openapi/harness-base-pme.yaml`)
- [x] **Redator** — User Stories (se aplicável) ✅ (`user-stories/fluxos-principais.md`)
- [x] **Redator** — Code/Spec Matrix ✅ (`traceability/code-spec-matrix.md`)

## Fase 5: Revisão ✅

- [x] **Revisor** — Revisão cruzada de specs ✅ (10 inconsistências encontradas e resolvidas)
- [x] **Revisor** — Resolução de lacunas com o usuário ✅ (10 perguntas respondidas)
- [x] **Revisor** — Relatório de confiança final ✅ (`confidence-report.md`, 87% confiança geral)
- [x] **Correções de código (TDD)** ✅ — `AgentTemplate.editar()`, `AgentSession.aprovacao_expira_em`, TTL aprovação 72h, migration 0018
- [x] **Sandbox VM (provedor "vm")** ✅ — `permissoes/sandbox_vm.py` (SandboxVM via SSH), integração em `obter_sandbox()`, 5 settings de VM, 14 testes TDD verdes

---

## Agentes Independentes

> Execute estes agentes quando os recursos estiverem disponíveis — podem rodar em qualquer fase.

- [ ] **Visor** — Análise de interface via screenshots
- [ ] **Data Master** — Análise completa do banco de dados
- [ ] **Design System** — Extração de tokens de design
- [ ] **Tracer** — Análise dinâmica (requer sistema acessível)

---

## Próximo passo

Após o Time de Descoberta concluir e o `_reversa_sdd/` estar populado, você pode disparar um dos fluxos seguintes:

- `/reversa-migrate`: orquestrador do **Time de Migração** (Paradigm Advisor → Curator → Strategist → Designer → Screen Translator → Inspector). Gera as specs do sistema novo. Saída em `_reversa_sdd/migration/` e `_reversa_sdd/screens/`.
- `/reversa-reconstructor`: gera plano bottom-up para reimplementar o software a partir das specs do legado (uma tarefa por sessão).
