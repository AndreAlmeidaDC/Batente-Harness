# Escopo do Sistema de Gestão de IA (SGIA)

> Harness Base PME — Escopo do SGIA  
> Versão: 1.0 · Data: 11/11/2026  
> Parte do Sistema de Governança de IA — [Índice Geral →](../README.md)  
> Referência: ISO/IEC 42001 (Cláusula 4.3)

---

## 1. Propósito do SGIA

O Sistema de Gestão de IA (SGIA) do Harness Base PME tem como propósito garantir o desenvolvimento, implantação e operação responsáveis de agentes de IA no ambiente multi-tenant de PMEs, atendendo aos requisitos da ISO/IEC 42001:2023, LGPD (Lei 13.709/2018) e PL 2338/2023.

---

## 2. Limites Organizacionais

O SGIA abrange:

| Componente | Incluído | Justificativa |
|------------|----------|---------------|
| Plataforma Harness Base PME (código) | Sim | Código-fonte versionado no repositório |
| Aplicação Django + agentes de IA | Sim | Core do produto |
| Bancos de dados (PostgreSQL, EpochDB) | Sim | Armazenamento de dados operacionais e de auditoria |
| Redis (broker Celery) | Sim | Processamento assíncrono de sessões |
| Docker Compose (infraestrutura) | Sim | Orquestração de containers |
| Tenants (PMEs clientes) | Sim | Cada tenant é um escopo isolado |
| Usuários finais (funcionários do tenant) | Sim | Interagem com agentes via chat |
| Provedores de LLM externos (OpenAI, Anthropic, etc.) | Parcial | Apenas como provedores configurados via BYOK; não são geridos pelo SGIA |
| Sandboxes de execução de ferramentas | Sim | Provedores configurados (docker em dev, efêmero em produção) |
| Phoenix (observabilidade LLM) | Parcial | Telemetria de traces/custos/latência (não conteúdo de conversa em produção) |

---

## 3. Limites Funcionais

O SGIA cobre as seguintes funções:

| Função | Descrição |
|--------|-----------|
| Criação e edição de agentes | Wizard de 4 etapas no Designer |
| Execução de sessões de chat | React loop com guardrails e RAG |
| Aprovação de tools mutáveis | Inbox de aprovação humana |
| Auditoria e trilha de decisões | Dashboard de auditoria, timeline, grafo |
| Controle de custos e billing | Painel de métricas, tokens por modelo |
| Retenção e anonimização (LGPD) | `limpar_retidos()`, `anonymizar_logs()` |
| Classificação de risco de agentes | `classificar_risco()` (PL 2338) |
| Avaliação de impacto (DPIA) | `gerar_dpia()` |

---

## 4. Fora do Escopo

O SGIA **não** abrange:

| Item | Motivo |
|------|--------|
| Conteúdo de conversa em log (produção) | `LOG_CONTEUDO_CONVERSA=False` — apenas metadados |
| Chaves de API dos provedores LLM | Armazenadas no Vault (referência apenas) |
| Decisões finais de negócio dos usuários | Cabem ao usuário humano, não à IA |
| Dados sensíveis (saúde, biometria, menores) | Não coletados por design da plataforma |
| Provedores externos de LLM | Geridos pelo tenant via BYOK |

---

## 5. Interfaces Externas

| Interface | Tipo | Controle de Segurança |
|-----------|------|----------------------|
| Chat HTTP (`/chat/`) | Entrada do usuário | Autenticação, CSRF, isolamento por tenant |
| Endpoint AJAX (`/chat/<id>/ajax/`) | Polling de status | Autenticação, JSON apenas |
| Auditoria (`/auditoria/`) | Saída de relatórios | Apenas tenant admin / super admin |
| LGPD (`/compresa/*`) | Direitos do titular | Autenticação, escopo por tenant |
| Billing/LLM config | Configuração de provedores | Tenant admin apenas |
| Internal embed (`/internal/embed/`) | Serviço RAG | Rede `backend` interna, sem porta no host |

---

## 6. Dependências do SGIA

| Dependência | Crítica | Mitigação |
|-------------|---------|-----------|
| PostgreSQL | Sim | Backup, restore verificado, rollback por tag |
| Redis | Sim (agendamentos) | `CELERY_TASK_ALWAYS_EAGER` em dev |
| EpochDB | Sim (RAG) | Modo embarcado ou remoto, com fallback |
| Provedores LLM (BYOK) | Sim | Múltiplos provedores (17 disponíveis) |
| Sandbox de ferramentas | Não | Pode ser desativado em produção |

---

## 7. Revisão do Escopo

O escopo do SGIA é revisado:

- Anualmente (revisão periódica da direção)
- Quando houver mudança significativa na arquitetura
- Quando houver nova legislação aplicável (LGPD, PL 2338, ISO 42001)

---

*Documento mantido pelo time de governança. Qualquer mudança nos limites do SGIA deve ser refletida aqui e nos documentos vinculados (`politica-ia.md`, `gestao-risco.md`, `iso42001.md`).*