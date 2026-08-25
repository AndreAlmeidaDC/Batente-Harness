# Interface: AgentWorkflow (Multi-Agente)

> Como o usuário cria e usa workflows com múltiplos agentes.

---

## Visão do Leigo

> "Eu monto um time de agentes e eles trabalham juntos, um após o outro."

---

## Fluxo de Uso

### 1. Criar Workflow (Wizard 4 etapas)

```
┌─────────────────────────────────────────┐
│  Criar Workflow — Etapa 1: Selecionar   │
├─────────────────────────────────────────┤
│                                         │
│  Selecione os agentes do seu time:      │
│                                         │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐│
│  │ 📋       │ │ ✍️       │ │ 🔍       ││
│  │Pesquisa- │ │ Redator  │ │ Revisor  ││
│  │dor       │ │          │ │          ││
│  │   [✓]    │ │   [✓]    │ │   [✓]    ││
│  └──────────┘ └──────────┘ └──────────┘│
│                                         │
│  Mínimo: 2 agentes                      │
│  Máximo: 10 agentes                     │
│  Selecionados: 3                        │
│                                         │
│  [Próximo →]                            │
└─────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────┐
│  Criar Workflow — Etapa 2: Ordem        │
├─────────────────────────────────────────┤
│                                         │
│  Defina a ordem e o papel de cada agente:│
│                                         │
│  1. 📋 Pesquisador — "pesquisador"      │
│     ↓                                   │
│  2. ✍️ Redator — "redator"              │
│     ↓                                   │
│  3. 🔍 Revisor — "revisor"              │
│                                         │
│  [↕️ Arrastar para reordenar]           │
│                                         │
│  [← Anterior]  [Próximo →]              │
└─────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────┐
│  Criar Workflow — Etapa 3: Testar       │
├─────────────────────────────────────────┤
│                                         │
│  Teste com uma mensagem:                │
│                                         │
│  Input: "Pesquise sobre IA generativa"  │
│                                         │
│  Resultado:                             │
│  ┌─────────────────────────────────────┐│
│  │ 📋 Pesquisador: "IA generativa é   ││
│  │    um campo que..."                 ││
│  │ ✍️ Redator: "A inteligência         ││
│  │    artificial generativa..."        ││
│  │ 🔍 Revisor: "Texto revisado e      ││
│  │    aprimorado..."                   ││
│  └─────────────────────────────────────┘│
│                                         │
│  [← Anterior]  [Próximo →]              │
└─────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────┐
│  Criar Workflow — Etapa 4: Publicar     │
├─────────────────────────────────────────┤
│                                         │
│  Nome: "Pipeline de Conteúdo"           │
│  Descrição: "Pesquisa → Redação →       │
│             Revisão"                    │
│                                         │
│  ✅ Agentes configurados: 3             │
│  ✅ Ordem definida                      │
│  ✅ Teste aprovado                      │
│                                         │
│  [Publicar Workflow]                    │
└─────────────────────────────────────────┘
```

### 2. Usar Workflow no Chat

```
┌─────────────────────────────────────────┐
│  Chat — Pipeline de Conteúdo            │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Crie um artigo sobre        │
│           sustentabilidade"             │
│                                         │
│  📋 Pesquisador está trabalhando...     │
│  ✍️ Redator aguardando...               │
│  🔍 Revisor aguardando...               │
│                                         │
│  ─────────────────────────────────────  │
│                                         │
│  ✍️ Redator está trabalhando...         │
│  🔍 Revisor aguardando...               │
│                                         │
│  ─────────────────────────────────────  │
│                                         │
│  🔍 Revisor está trabalhando...         │
│                                         │
│  ─────────────────────────────────────  │
│                                         │
│  Resultado final: [artigo completo]     │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Cards de Agente
- **Tipo:** Card com ícone, nome, toggle
- **Seleção:** Checkbox no canto inferior direito
- **Estilo:** Borda azul quando selecionado

### Indicador de Progresso
- **Tipo:** Barra horizontal com etapas
- **Estado:** Concluído (verde), em andamento (azul), aguardando (cinza)
- **Posição:** Topo do chat durante execução

### Badge de Papel
- **Tipo:** Tag colorida
- **Cores:** Pesquisador (azul), Redator (verde), Revisor (roxo)
- **Posição:** Abaixo do nome do agente no chat

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Título Etapa 1 | "Selecione os agentes do seu time" |
| Título Etapa 2 | "Defina a ordem e o papel de cada agente" |
| Título Etapa 3 | "Teste com uma mensagem" |
| Título Etapa 4 | "Publicar Workflow" |
| Limite | "Mínimo: 2 agentes / Máximo: 10 agentes" |
| Progresso | "{agente} está trabalhando..." |
| Aguardando | "{agente} aguardando..." |
| Resultado | "Resultado final" |

---

**Interface intuitiva. Score: 9/10.**
