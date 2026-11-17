# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Aplicação web existente (não greenfield): Python 3.13+, Django 5.x, templates server-rendered + HTMX + JavaScript pontual, Tailwind CSS (CDN no shell atual) e Material Symbols; orquestração de agentes com LangGraph/Celery/Redis, PostgreSQL, RAG sobre EpochDB, observabilidade OpenTelemetry/Phoenix. O redesenho de UX preserva a stack e os contratos atuais, evoluindo a interface de forma incremental.

## Users

- **Admin da Empresa (tenant admin):** responsável por ativar a Empresa, publicar a Política de IA, configurar modelo/chaves, estruturar a equipe (organograma), gerir pessoas/acessos e garantir conformidade. Atua no contexto de uma Empresa (tenant).
- **Supervisores e admin de matriz/filial:** gerenciam departamentos e colaboradores digitais no seu escopo, criam/ajustam agentes, executam e acompanham rotinas, aprovam ações e consultam auditoria conforme permissão.
- **Funcionários/operadores:** usam o chat com colaboradores digitais, retomam sessões, acompanham resultados e participam de aprovações no seu escopo.
- **Auditores/perfis de leitura:** consultam auditoria, custos, trilhas e evidências conforme nível de governança.
- **Superusuário de plataforma:** cria/provisiona Empresas e gerencia a plataforma (portal super-admin), fora do uso operacional diário de uma Empresa.

Contexto típico: PMEs brasileiras que querem operar agentes de IA com governança, sem depender de conhecimento profundo de infraestrutura; uso recorrente pós-configuração (conversar, aprovar, acompanhar tarefas/custos, ajustar capacidades) e ativação guiada de novas Empresas.

## Product Purpose

Harness Base PME é uma plataforma multi-tenant no-code para criar, operar e governar colaboradores digitais (agentes de IA) em PMEs. O produto permite estruturar a Empresa (organograma e áreas), “contratar” colaboradores com perfil profissional (objetivos, competências, ferramentas, comportamento e modelo), conversar com eles, executar rotinas agendadas/por gatilho, aprovar ações sensíveis e acompanhar custos, saúde e auditoria — com isolamento por Empresa e controles de governança.

**Sucesso (redesenho de UX):** após a ativação, usuários encontram e executam tarefas recorrentes com menos atrito e menos jargão; cada nova Empresa é ativada por uma trilha clara (Política de IA obrigatória primeiro) até o primeiro colaborador útil; o organograma é a fonte da verdade da equipe; a criação de colaborador segue a analogia de “perfil/currículo de uma pessoa” com Governança + Política de IA aplicados automaticamente; e a operação (aprovações, falhas, agenda de tarefas em visão macro mensal e operacional) fica visível em um lugar, sem enfraquecer segurança, auditoria ou enforcement.

## Positioning

Diferencia-se por combinar, em um único produto para PME: **multi-tenancy com isolamento rígido**, interface **no-code orientada a equipe** (organograma e colaboradores como “pessoas” da Empresa), **governança por construção** (Política de IA por Empresa, gate e enforcement fail-closed, kit de compliance aplicado ao colaborador), **operação rastreável** (sessões, tarefas agendadas/gatilhos, aprovações, trilha e custos) e **integrações/capacidades governadas** (LLM/BYOK, RAG, MCP, ferramentas REST, A2A, plugins, skills) — com linguagem e fluxos adequados a usuários não técnicos, sem abrir mão de controles avançados.

## Operating Context

- **Ativação de Empresa:** provisionamento cria base mínima (área/nível/config); o admin da Empresa publica a Política de IA para liberar o ambiente (gate). Em seguida, uma trilha guiada e retomável conduz a conexão de IA (modelo/chave), estrutura/organograma, capacidades opcionais e primeiro colaborador.
- **Uso recorrente:** conversas (sessões) com colaboradores, retomada de histórico, respostas com fontes RAG e trace sob demanda; aprovações humanas (Inbox/gates) para ações sensíveis.
- **Operação:** rotinas dos colaboradores como tarefas agendadas (CRON) ou por gatilho (e-mail/webhook/manual), com execuções, status, resultado e vínculo a sessão/trace; monitoramento de falhas, custos e saúde.
- **Construção:** organograma (áreas e colaboradores, vagas, mover/alocar), criação/edição de colaborador via perfil (identidade, objetivos, competências/conhecimento, ferramentas, comportamento/limites, modelo) e ações avançadas contextuais (chat-teste, compilação, auditoria).
- **Administração:** ajustes de modelos/chaves, conhecimento/RAG, integrações e skills, pessoas/acessos/níveis, política de IA, auditoria, painéis e direitos do titular (LGPD).

## Capabilities and Constraints

- **Capacidades existentes:** agentes/templates com ciclo de vida e modo chat/executor; chat com polling/AJAX, retry e trace (live_status/steps); RAG híbrido (EpochDB, escopo tenant); 17 provedores BYOK + plataforma com roteamento; ferramentas MCP/REST/A2A/plugins/skills; agendamentos (CRON/EMAIL/WEBHOOK/MANUAL) e execuções com sessão/trace; inbox de aprovações; auditoria, observabilidade e painéis de custo/segurança; governança (departamentos, usuários, níveis), Política de IA (canvas/publicação) e portal LGPD.
- **Restrições duráveis:** isolamento multi-tenant estrito em toda query/ação; Política de IA por Empresa com **gate de UI** e **enforcement fail-closed** sem política ativa (provedor, tools, A2A, plugins, skills) — a UI reflete, o backend garante; kit de governança/compliance aplicado aos colaboradores; segredos não expostos; ações sensíveis autorizadas por papel/capacidade/escopo.
- **Evoluções alvo do redesenho (a implementar de forma incremental):** estado persistido da trilha de ativação (1–6, pular = pendência retomável), agregador de prontidão da Empresa, agenda consolidada com visão calendário mensal macro + operacional, fluxo unificado organograma/perfil-currículo com opções filtradas pela política, e navegação por intenção (Usar/Construir/Ativação/Admin & Integrações).
- **Fatos indecididos (produto/implantação):** escolhas finais de preferência de usuário (favoritos), granularidade de eventos de indexação na fila de atenção e eventuais ajustes finos de copy/ícones — resolver na implementação sem violar as restrições acima.

## Brand Commitments

- **Nome do produto:** Harness Base PME (shell atual: “Harness Base — Sovereign AI”). Manter identidade reconhecível; no uso operacional priorizar o nome da **Empresa** como contexto.
- **Linguagem:** pt-BR, tom claro e profissional, orientado a PME; analogia de equipe (“Empresa”, “colaborador digital”, “contratar”, “perfil/currículo”, “área”, “pessoas e acessos”) no lugar de jargão técnico quando possível.
- **Confiabilidade e governança visíveis:** estados, pendências, política ativa e limites sempre comunicados de forma explícita (sem prometer capacidade não autorizada/não configurada).

## Evidence on Hand

- **Mock de referência do redesenho:** `docs/ux-mock-pos-configurado.html` (variação super clean: ícones, tooltips, trilha de ativação, prontidão, início, operação com agenda mensal macro, organograma e perfil-currículo com kit+política automáticos, ajustes).
- **Especificação de UX/front-end:** `_reversa_sdd/front-end/README.md` e `01`–`08` (visão/princípios, jornadas/IA, telas e componentes, mapa front↔back e contratos, integrações, plano, matriz de permissões, catálogo completo de rotas/páginas).
- **Contexto técnico e de governança:** `AGENTS.md`, `README.md`, `docs/politica-ia-canvas-e-enforcement.md`, `docs/standards/*`.
- **Ausências a não fabricar:** métricas reais de uso, depoimentos/clientes, certificações externas ou garantias não implementadas; dados de demonstração no mock são ilustrativos.

## Product Principles

1. **Clareza antes de densidade:** mostrar primeiro o que importa para a tarefa atual; detalhes técnicos e avançados sob demanda (progressive disclosure).
2. **Governança por construção:** política, permissões e compliance são pré-requisitos visíveis e aplicados automaticamente — nunca contornados pela interface.
3. **Um modelo mental de equipe:** a Empresa opera por organograma e colaboradores com perfil profissional; criação e gestão convergem em um fluxo coerente.
4. **Estado explícito e acionável:** prontidão, pendências, falhas e limites sempre indicados com próximo passo claro.
5. **Evolução incremental segura:** preservar isolamento, auditoria e contratos de back-end; redesenho orientado por intenção, validado por escopo/tenant e permissões.

## Accessibility & Inclusion

- Interface em pt-BR, com rótulos claros e feedback de estado textual/semântico (não apenas cor).
- Tooltips enriquecem, mas **não** são o único canal de informação necessária; controles acessíveis por teclado e foco visível.
- Alvos de toque adequados, contraste consistente e respeito a `prefers-reduced-motion` em animações/transições.
- Mensagens de erro/bloqueio acionáveis (ex.: sem política, sem LLM, sem permissão, tarefa falhou) com orientação de correção.
- Responsividade para uso em desktop e telas menores (navegação recolhível; calendário macro com fallback operacional).
