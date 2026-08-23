# Onboarding: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Conceitos-chave

| Conceito | O que é |
|----------|---------|
| **AgentSpec** | Especificação declarativa do agente (persona, kit, tools, gates, verifiers, limites, schema de saída, modelo). É o contrato entre o designer no-code e o runtime |
| **Blueprint (kit)** | Topologia de grafo reutilizável (`react_loop`, `vision_loop`, `spec_loop`, `geracao_loop`, `analista_dados`). "Kit" escolhido por intencionalidade humana |
| **Checkpointer Postgres** | Estado durável do grafo por `thread_id`; permite replay, time-travel e retomada pós-crash |
| **ServicoDeModelos** | Fábrica de chat models LangChain por tenant/agente; resolve BYOK/plataforma via Vault |
| **interrupt()** | Mecanismo nativo do LangGraph de congelar/retomar o grafo para aprovação humana |
| **Event store + CustoRecurso** | Trilha auditável de cada nó/LLM/tool/gate/aprovação com custo; base de faturamento |
| **A2A** | Protocolo de comunicação externa entre agentes/sistemas (v1.0, Linux Foundation); MCP fica interno |
| **Skill = personalidade** | SKILL.md vira a "cara" do agente; a estrutura/segurança ficam no código |

## Fluxo mínimo de uso (após a feature)

1. Supervisor cria agente no designer: escolhe **kit**, **personalidade (skill)**, **modelo** e **tools**.
2. O designer compila um `AgentSpec` válido + SKILL.md no catálogo.
3. O agente nasce **PRONTO** (dorme). O supervisor **ativa** (custo de provisionamento).
4. Funcionário conversa com o agente; cada passo vira evento auditável com custo.
5. Ações mutáveis congelam via `interrupt()` para aprovação humana; retomam após decisão.
6. Ação/entrega verificada (verifiers) com limite de correções.
7. Supervisor e admin acompanham rastreio replayável e custo por recurso nos painéis.
8. Sistemas externos conversam com agentes via **A2A** (AgentCard + tasks).

## Perguntas frequentes

**"Agente visual/spec/imagem usa outra base?"** Não. A base (trilha, segurança, custo, aprovação, verificação) é a mesma; muda só o kit.

**"O analista de dados é um agente premium?"** Não — segue o mesmo padrão de cobrança: agente criado + execução. Nasce PRONTO e é ativado sob demanda.

**"Monitoramento sai da plataforma?"** Não. Observabilidade é self-hosted (OTel + event store); nenhum dado sai da infraestrutura controlada.