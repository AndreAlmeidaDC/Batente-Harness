# Equipe Digital - Manual do Usuario

> **Equipe Digital** e a interface visual para gerenciar seu time de agentes de IA como se fosse uma equipe real de uma empresa. Tudo e apresentado em um **organograma** (arvore hierarquica) onde cada departamento tem um **Gestor** e varios **Colaboradores** (operadores).

---

## 1. O que e a Equipe Digital?

A Equipe Digital transforma a complexidade tecnica de criar e gerenciar agentes de IA em algo familiar: **gestao de pessoas**.

| Conceito Tecnico | Equivalente PME |
|------------------|-----------------|
| Agent Template | Colaborador Digital |
| Supervisor Agent | Gestor de Setor |
| Department | Departamento |
| Tool / MCP / REST | Ferramenta de Trabalho |
| RAG / Knowledge | Conhecimento do Departamento |

---

## 2. Acessando a Equipe Digital

### Navegacao
- **Sidebar** → **Equipe** → **Organograma**
- URL direta: `/equipe/`

### Estrutura da Pagina
```
┌─────────────────────────────────────────────────────────────┐
│  [+] Novo Colaborador                                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                    EMPRESA DEMO                      │   │
│  │                                                      │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │   │
│  │  │ FINANCEIRO  │  │   VENDAS    │  │  MARKETING  │ │   │
│  │  │  (Gestor)   │  │  (Gestor)   │  │  (Gestor)   │ │   │
│  │  │     ↓       │  │     ↓       │  │     ↓       │ │   │
│  │  │ [Operador]  │  │ [Operador]  │  │ [Operador]  │ │   │
│  │  │ [Operador]  │  │ [Operador]  │  │             │ │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘ │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Hierarquia da Equipe

### Gestor de Setor (Supervisor)
- E o responsavel pelo departamento
- Pode ter **um unico gestor** por departamento
- Visual: card com fundo branco/cinza (gradiente)
- Funcoes: supervisao, aprovacao de acoes, delegacao

### Colaboradores (Operadores)
- Sao os agentes que executam tarefas
- Cada um pertence a **um departamento**
- Podem ser criados via wizard ou biblioteca
- Visual: cards brancos com bordas coloridas

---

## 4. Criando um Novo Colaborador

### 4.1 Acessando o Wizard
1. Clique no botao **[+] Novo Colaborador** (canto superior esquerdo)
2. O wizard abrira com 4 etapas

### 4.2 Etapas do Wizard

```
┌─────────────────────────────────────────────────────────────┐
│  ETAPA 1: Quem e ele?                                      │
├─────────────────────────────────────────────────────────────┤
│  Nome: [________________]                                   │
│  Cargo: [________________]                                  │
│  Departamento: [▼ Financeiro]                               │
│  [ ] E Gestor de Setor                                      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  ETAPA 2: Ferramentas de Trabalho                           │
├─────────────────────────────────────────────────────────────┤
│  Ferramentas MCP:                                           │
│  [x] 📁 Google Drive                                        │
│  [ ] 📧 Gmail                                               │
│                                                             │
│  Ferramentas REST:                                          │
│  [x] 📊 Consultar Estoque                                   │
│  [ ] 📝 Criar Pedido                                        │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  ETAPA 3: Conhecimento (RAG)                                │
├─────────────────────────────────────────────────────────────┤
│  Quais fontes de conhecimento este colaborador pode usar?   │
│                                                             │
│  [x] Empresa (todas as bases)                               │
│  [x] Departamento (bases do setor)                          │
│  [ ] Pessoal (apenas do colaborador)                        │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  ETAPA 4: Modelo de IA                                      │
├─────────────────────────────────────────────────────────────┤
│  Qual modelo de IA este colaborador deve usar?              │
│                                                             │
│  ( ) Gemini 2.5 Flash                                       │
│  (●) GPT-4o                                                 │
│  ( ) Claude 3.5 Sonnet                                      │
└─────────────────────────────────────────────────────────────┘
```

### 4.3 Finalizando a Criacao
1. Clique em **[Criar Colaborador]**
2. O colaborador aparecera no organograma do departamento escolhido
3. Kit Harness ja estara ativo (verificacao de saida + compliance)

---

## 5. Editando um Colaborador

### Acessando a Edicao
- Clique no **card do colaborador** no organograma
- Ou use o botao **[Editar]** no card

### Secoes de Edicao

| Secao | Descricao |
|-------|-----------|
| **Identificacao** | Nome, cargo, descricao |
| **Persona** | Tom de voz, estilo, objetivo |
| **Ferramentas** | MCP, Skills, REST (permissoes) |
| **Gates** | Aprovacao humana para acoes criticas |
| **Modelo LLM** | Provedor e modelo de IA |
| **Hiperparametros** | Temperatura, max tokens, etc. |
| **Conhecimento** | Camadas RAG ativas |
| **Kit Harness** | Verificacao de saida + compliance |

### Restricao de Ferramentas (Tool Allowlist)

O campo **"Ferramentas de Trabalho"** no designer controla quais ferramentas o colaborador pode usar:

```json
{
  "tool_allowlist": ["google_drive", "rest_estoque", "rest_pedidos"]
}
```

- **Lista vazia** = todas as ferramentas REST disponiveis
- **Lista com itens** = apenas as ferramentas listadas

---

## 6. Migrando um Colaborador

### Quando Usar?
- Transferir um colaborador para outro departamento
- Reorganizar a equipe

### Como Mover
1. Clique no botao **[Mover]** no card do colaborador
2. Selecione o departamento de destino
3. Confirme a migracao

### Atencao: Revisao de Conhecimento

> ⚠️ **Importante:** Se o colaborador possui documentos RAG vinculados ao departamento atual, eles podem ficar inacessiveis apos a mudanca. Verifique as configuracoes de Conhecimento apos mover.

| Item | Efeito ao Mover |
|------|-----------------|
| Ferramentas MCP | ✅ Nao afeta (vinculadas ao agente) |
| Skills | ✅ Nao afeta (vinculadas ao agente) |
| Config LLM | ✅ Nao afeta (e do agente) |
| RAG Departamento | ⚠️ Muda para o novo departamento |
| RAG Empresa | ✅ Continua acessivel |
| Permissoes de Acesso | ⚠️ Reflete novo departamento |

---

## 7. Organograma: Funcionalidades Visuais

### Indicador de Execucao
- Quando um colaborador esta executando uma tarefa, o card fica **pulsante** (animacao CSS)
- Atualizacao a cada 5 segundos via HTMX

### Cards por Status

| Status | Cor do Card |
|--------|-------------|
| ATIVO | Borda verde (success) |
| EM ACAO | Pulsante (animate-pulse) |
| RASCUNHO | Borda amarela (warning) |
| INATIVO | Cinza (muted) |

### Legenda Visual

```
┌─────────────────────────┐
│ 🟢 ATIVO                │  Card com borda verde
│ 🟡 EM ACAO              │  Card pulsante
│ 🟠 RASCUNHO             │  Card com borda amarela
│ ⚪ INATIVO               │  Card cinza
└─────────────────────────┘
```

---

## 8. Kit Harness de Seguranca

Todo colaborador criado via wizard nasce com o **Kit Harness** ativo automaticamente:

### Componentes do Kit

| Componente | Funcao |
|------------|--------|
| **LLM-as-Judge** | Valida respostas antes de enviar ao usuario |
| **Correction Loop** | Corrige erros automaticamente |
| **Compliance LGPD** | Rastreia decisoes para auditoria |
| **Observabilidade** | Registra metricas de uso |

### Por que e Importante?
- **Seguranca:** Nenhuma resposta sai sem validacao
- **Compliance:** Todas as acoes sao rastreaveis
- **Qualidade:** Respostas passam por verificacao automatica

---

## 9. Rastreamento de Atividades

### Dashboard de Auditoria
- Todas as acoes dos colaboradores sao registradas
- Acesse via **Sidebar** → **Auditoria**
- Filtros por colaborador, departamento, periodo

### Metricas Disponiveis
- Tokens consumidos por colaborador
- Tempo medio de resposta
- Taxa de aprovacao/rejeicao
- Risco de conformidade

---

## 10. Perguntas Frequentes (FAQ)

### P: Posso criar um colaborador sem departamento?
**R:** Nao. Todo colaborador precisa pertencer a um departamento.

### P: Quantos gestores posso ter por departamento?
**R:** Apenas **um**. Se ja existir um gestor, o novo sera operador.

### P: O que acontece com as ferramentas ao mover?
**R:** As ferramentas (MCP, Skills, REST) sao **propriedade do colaborador** e nao mudam. Apenas o departamento muda.

### P: O RAG do colaborador e afetado?
**R:** Sim, parcialmente. A camada **"Departamento"** passa a buscar documentos do novo departamento. A camada **"Empresa"** nao muda.

### P: Como sei se um colaborador esta ativo?
**R:** O card fica com borda verde. Se estiver executando, fica pulsante.

### P: Posso excluir um colaborador?
**R:** Sim, pela tela de edicao. Recomendamos **inativar** ao inves de excluir para manter historico.

---

## 11. Glossario

| Termo | Significado |
|-------|-------------|
| **Organograma** | Arvore hierarquica da equipe |
| **Gestor** | Supervisor do departamento |
| **Colaborador** | Agente que executa tarefas |
| **Wizard** | Assistente de criacao passo a passo |
| **Kit Harness** | Pacote de seguranca e compliance |
| **Tool Allowlist** | Lista de ferramentas permitidas |
| **RAG** | Retrieval Augmented Generation (conhecimento) |
| **HTMX** | Tecnologia para atualizacoes dinamicas |

---

## 12. Suporte

Para duvidas ou problemas:
1. Verifique este manual
2. Consulte a documentacao da feature em `_reversa_sdd/feature-orquestracao-pme/`
3. Acesse o dashboard de auditoria para verificar logs
4. Contate o administrador do sistema
