# Política de IA — Harness Base PME

> Harness Base PME — Política Oficial de Inteligência Artificial  
> Versão: 1.0 · Data: 11/11/2026  
> Parte do Sistema de Governança de IA — [Índice Geral →](../README.md)

---

## 1. Apresentação na Instalação

Esta Política de IA é **apresentada automaticamente na primeira instalação** da plataforma e deve ser aceita pelo responsável técnico do tenant antes de qualquer agente ser criado ou qualquer dado ser processado. Ela serve como documento referenciador para todos os agentes de IA operados pela plataforma.

---

## 2. Princípios da Política de IA

| Princípio | Compromisso do Harness Base PME |
|-----------|---------------------------------|
| **Uso responsável** | IA é usada para auxiliar, não substituir, a decisão humana |
| **Transparência** | Usuários são sempre informados quando interagem com um agente de IA |
| **Explicabilidade** | Toda decisão automatizada deixa rastro completo (prompt → raciocínio → resposta) |
| **Supervisão humana** | Ações de alto risco requerem aprovação humana antes da execução |
| **Segurança de dados** | Dados são isolados por tenant e criptografados em trânsito |
| **Privacidade** | Dados pessoais são anonimizados após 90 dias e eliminados após 180 dias |
| **Não discriminação** | Evals automáticos detectam e alertam sobre viés nas respostas |
| **Rastreabilidade** | Cada decisão deixa trilha imutável para auditoria |

---

## 3. Escopo de Aplicação

Esta política aplica-se a:

- Todos os agentes de IA criados e operados pelo Harness Base PME
- Todos os tenants (PMEs) que utilizam a plataforma
- Todos os usuários finais que interagem com agentes via chat ou outras interfaces
- Todos os dados processados pelos agentes (prompts, respostas, reasoning, tokens, custos)

Não aplica-se a:

- Dados sensíveis (saúde, biometria, menores, convicções religiosas) — não coletados por design
- Decisões finais de negócio — sempre cabem ao usuário humano

---

## 4. Referenciamento pelos Agentes

Cada agente criado na plataforma:

1. **Recebe a Política de IA como system prompt** — o documento é injetado no system message do agente no início de cada sessão
2. **Exibe badge "Decisão IA"** — o chat informa ao usuário que está interagindo com IA
3. **Deixa rastro completo** — `AgentTraceEvent` registra prompt, raciocínio e resposta para cada interação
4. **Está sujeito a classificação de risco** — agentes de maior risco requerem supervisão humana mais rígida

---

## 5. Obrigações do Tenant

O tenant (PME contratante) se compromete a:

- Não inserir dados sensíveis (CPF, saúde, biometria, menores) nos prompts dos agentes
- Designar um responsável pela governança de IA dentro da organização
- Revisar e aceitar a Política de IA antes de criar agentes
- Responder a solicitações de direitos do titular (acesso, correção, eliminação) dentro dos prazos legais

---

## 6. Obrigações do Harness Base PME

O Harness se compromete a:

- Manter isolamento rígido entre tenants (nenhum dado vazia entre PMEs)
- Oferecer mecanismos de exportação, correção e eliminação de dados (LGPD Art. 18)
- Anonimizar dados pessoais após 90 dias e eliminar após 180 dias
- Manter trilha de auditoria imutável de todas as decisões de IA
- Oferecer classificação de risco para cada agente criado
- Disponibilizar avaliação de impacto (DPIA) a cada 6 meses

---

## 7. Versão e Revisão

| Versão | Data | Alteração | Responsável |
|--------|------|-----------|-------------|
| 1.0 | 11/11/2026 | Versão inicial | Time de Governança |

Esta política é revisada anualmente ou sempre que houver mudança significativa na legislação (LGPD, PL 2338) ou na norma ISO 42001.

---

*Este documento é o referenciador oficial de IA da plataforma. Ele é injetado como system prompt nos agentes e disponível na interface de governança para consulta a qualquer momento.*