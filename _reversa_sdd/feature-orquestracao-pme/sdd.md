# SDD: Orquestracao Visual PME (Gemeo Digital)

> **Status:** Implementado e funcional
> **Manual do Usuario:** `interface_no_code/EQUIPE_DIGITAL.md`

## 1. Arquitetura de Componentes (Backend)

### 1.1. Servico do Organograma (JSON Builder)
O motor responsavel por transformar dados relacionais planos em uma estrutura de arvore hierarquica isolada por Tenant.
- **Arquivo:** `interface_no_code/services/organograma_service.py`
- **Funcao Principal:** `gerar_arvore_equipe(tenant_id: UUID) -> dict`
- **Regra de Negocio:**
  - Busca todos os `Department` de `tenant_id`.
  - Para cada `Department`, identifica `supervisor_agent_id` (o Gestor).
  - Agrupa todos os demais `AgentTemplate` do departamento como Operadores (sub-agentes).
  - Retorna uma estrutura: `{ "tenant": "Empresa", "departamentos": [ { "id": "...", "nome": "Vendas", "gestor": { ... }, "operadores": [ ... ] } ] }`

### 1.2. Integracao do "Kit Harness" (Verificacao Obrigatoria & Compliance)
Ao alocar ou criar um agente via novo `wizard_contratacao`, a camada estrutural da plataforma nao pode ser ignorada. O "Kit Harness" assegura que todo agente criado atraves da abstracao do Gemeo Digital atenda integralmente a todos os modulos core do sistema:
- **Verificacao e Validacao (Fases 7.10 e 7.11):** Injecao automatica das ferramentas de *Correction Loop* e *LLM-as-Judge* para garantir saidas seguras antes de responder ao usuario ou tomar acoes.
- **Compliance e LGPD (Modulo Auditoria):** As sessoes dos agentes recem-criados sao automaticamente atreladas ao `AgentTraceEvent` e enviadas ao dashboard de auditoria, garantindo conformidade com a LGPD e o PL 2338 (rastreabilidade de decisoes automatizadas).
- **Observabilidade:** Metricas de tokens, risco de resposta e performance sao injetadas nativamente (`observabilidade/metrics.py`), permitindo a visao analitica de consumo no Billing sem esforco adicional do usuario. Os logs de runtime agora usam formato JSON padronizado com tenant, dept, session, tool, model, status, latencia e custo.
- **Anonimizacao de Dados Sensíveis:** Prompts e metadados contendo CPF passam por mascaramento automatizado antes de persistirem em traces antigos, evitando exposicao indevida em logs e exportacoes.
- **Selecao da Biblioteca da Empresa:** O Wizard permite criar um Agente do Zero OU selecionar um Agente ja existente da biblioteca da empresa (importando templates inativos/rascunhos para o organograma ativo).
- **Memoria e Contexto (RAG):** O Wizard inclui a selecao simplificada de camadas de conhecimento (bases da empresa), mapeadas internamente para a configuracao de RAG da plataforma.
- **Padrao de Conexao Automatica:** A comunicacao inter-departamental ("Passar a bola") sera estabelecida por padrao usando injecao no System Prompt via ToolBus. Se Vendas escala para o Financeiro, o sistema injeta nativamente a rota do supervisor financeiro como endpoint autorizado.

### 1.3. Delegacao de Tarefas (Rotas de HTMX e Tooling)
- **Visualizacao Ativa:** A view do organograma implementara HTMX *polling* `hx-get="/equipe/status-execucao"` a cada 5 segundos se a pagina detectar sessoes abertas no tenant (usando `AgentSession.objects.filter(status="RUNNING")`). Se `RUNNING`, a view anexa a classe `animate-pulse` a borda do AgentTemplate correspondente no HTML.
- **Logica de Grafo Nativo:** A Delegacao "Passar a bola" sera traduzida como a ferramenta nativa `delegar_acao(alvo_id, contexto)`, injetada no System Prompt do Agente pelo `agente_runtime`. O `alvo_id` pode ser o ID do Gestor ou de um Departamento vizinho.

### 1.4. Migracao de Colaboradores
- **View:** `mover_agente` em `interface_no_code/views_equipe.py`
- **Endpoint:** POST `/equipe/mover/`
- **Protecao:** `@requerir_supervisor`
- **Funcionalidade:** Move um agente para outro departamento
- **Avisos:** Inclui alerta sobre impacto no RAG (camada departamento)

### 1.5. Restricao de Ferramentas (Tool Allowlist)
- **Campo:** `AgentTemplate.tool_allowlist` (JSONField)
- **Logica:** Lista de ferramentas permitidas para o agente
- **Vazio:** Todas as ferramentas REST disponiveis
- **Filtragem:** Aplicada em `agente_runtime/ferramentas.py::montar_tools()`

---

## 2. Views e Templates

| Caminho | Responsabilidade |
| :--- | :--- |
| `interface_no_code/urls.py` | Rotas: `/equipe/`, `/equipe/contratar/`, `/equipe/mover/`, `/equipe/status-execucao/` |
| `interface_no_code/views_equipe.py` | Controladores HTMX, renderizacao da arvore, Wizard de Contratacao, mover_agente |
| `interface_no_code/templates/interface_no_code/equipe/organograma.html` | Layout da Arvore com HTMX e modais |
| `interface_no_code/templates/interface_no_code/equipe/wizard_contratacao.html` | Wizard de criacao (4 etapas) |
| `interface_no_code/templates/interface_no_code/designer/wizard_novo_agente.html` | Wizard unificado (alternativo) |

---

## 3. Plano de Testes (TDD Definitions)

Os testes devem ser criados **antes** da implementacao das views e servicos, seguindo o padrao da aplicacao em `interface_no_code/tests/`.

### 3.1. Testes do Servico de Organograma (`test_organograma_service.py`)
- `test_gerar_arvore_vazia`: Tenant sem departamentos retorna estrutura limpa, nao quebra.
- `test_gerar_arvore_hierarquia_correta`: Deve colocar o `supervisor_agent` no no `"gestor"` e os demais no array `"operadores"`.
- `test_gerar_arvore_isolamento_tenant`: Garante que `tenant_A` nao enxerga a estrutura de `tenant_B` (foco em seguranca Multi-Tenant).

### 3.2. Testes de Contratacao e Kit Harness (`test_wizard_equipe.py`)
- `test_wizard_contratacao_criar_operador_com_kit_harness`: SIMULA POST no wizard. VERIFICA se o `AgentTemplate` criado possui a configuracao do Kit Harness (validacao de saida / LLM-as-Judge vinculada e as tools restritas ativas) para evitar regressao das Fases 7.10 e 7.11.
- `test_wizard_contratacao_vinculo_departamento`: VERIFICA se um operador contratado herda corretamente o `department_id` passado no form e fica submisso ao `supervisor_agent` correspondente.

### 3.3. Testes Visuais e HTMX (`test_equipe_views.py`)
- `test_view_equipe_retorna_html_arvore`: Garantir renderizacao do template base com status 200.
- `test_htmx_status_execucao_agente_running`: Se houver uma `AgentSession` `RUNNING` para o "Assistente de Vendas", o endpoint HTMX deve retornar o fragmento HTML contendo a flag indicadora de pulsacao (`animate-pulse`).

---

## 4. Manual do Usuario

O manual completo esta disponivel em: **`interface_no_code/EQUIPE_DIGITAL.md`**

### 4.1. Conteudo do Manual

| Secao | Conteudo |
|-------|----------|
| 1. O que e a Equipe Digital? | Visao geral e conceitos |
| 2. Acessando | Navegacao e estrutura |
| 3. Hierarquia | Gestores e Operadores |
| 4. Criando Colaborador | Wizard em 4 etapas |
| 5. Editando | Secoes de edicao e tool allowlist |
| 6. Migrando | Mover entre departamentos |
| 7. Funcionalidades Visuais | Indicadores e status |
| 8. Kit Harness | Seguranca e compliance |
| 9. Rastreamento | Auditoria e metricas |
| 10. FAQ | Perguntas frequentes |
| 11. Glossario | Termos tecnicos |
| 12. Suporte | Canais de ajuda |

---

## 5. Melhorias Recentes

| Data | Melhoria | Status |
|------|----------|--------|
| 2025 | Card Gestor com contraste adequado (branco/cinza) | ✅ |
| 2025 | Aviso de revisao RAG no modal de mover | ✅ |
| 2025 | Botao Mover no card do operador | ✅ |
| 2025 | Opcao "E Gestor de Setor" no wizard | ✅ |
| 2025 | Selecao de modelo LLM no wizard | ✅ |
| 2025 | Ferramentas REST no wizard | ✅ |
| 2025 | Back arrow para voltar ao organograma | ✅ |
| 2026-09-08 | Logs JSON padronizados para auditoria e observabilidade | ✅ |
| 2026-09-08 | Mascaramento de CPF e dados sensíveis em traces e exportações | ✅ |
| 2026-09-08 | Validação do runtime ReAct, gates de aprovação e ToolBus | ✅ |
| 2026-09-08 | Ajuste de empacotamento do projeto para instalação editável local | ✅ |
| 2026-09-09 | Sidebar mobile e navegação base da interface autenticada | ✅ |
| 2026-09-09 | Inbox de aprovação com edição do payload antes da execução | ✅ |
| 2026-09-09 | Governança de risco por nível de aprovador e escalonamento de aprovação | ✅ |
| 2026-09-09 | Painel executivo por departamento/recurso e fila operacional | ✅ |

---

## 6. Estado Atual e Backlog Revisado

### 6.1. Entregues na fase atual

- Organização visual da interface e sidebar funcional em mobile/desktop
- Fluxo sequencial de melhorias com rastreio de passos
- Dashboard executivo agregando pedidos por departamento e recurso
- Engine de aprovação com exigência por nível de governança
- Edição de payload antes da aprovação, mantendo trilha de auditoria
- Cobertura de regressão para os cenários críticos de acesso e operação

### 6.2. Backlog aberto

| Item | Impacto | Prioridade | Status |
|------|---------|------------|--------|
| MCP validation + teste de conexão real | Integração externa | Alta | Em aberto |
| Configurações consolidadas e links de navegação | Operação/UX | Alta | Parcial |
| DeepSeek plugin bridge | Expansão de ecossistema | Média | Em aberto |
| Observabilidade self-hosted | Monitoramento e compliance | Média | Em aberto |
| Blueprints e kits avançados | Inovação de runtime | Baixa | Em aberto |

### 6.3. Conclusão de checkpoint

A plataforma já alcançou a maturidade necessária para operação governada em ambiente PME: isolamento multi-tenant, aprovação humana sensível ao risco, visibilidade executiva e testes de regressão verdes. O backlog restante é de expansão funcional e integração com ecossistemas externos, não de correção crítica de infraestrutura ou modelo de aprovação.
