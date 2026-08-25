# Interface: YAML Workflows + Builder Visual

> Como o usuário cria workflows declarativos (visual ou YAML).

---

## Visão do Leigo

> "Eu monto o fluxo arrastando blocos — se eu quiser, posso escrever YAML."

---

## Fluxo de Uso

### 1. Builder Visual (Default)

```
┌─────────────────────────────────────────┐
│  Workflow Builder — Pipeline de Análise  │
├─────────────────────────────────────────┤
│                                         │
│  ┌──────────┐     ┌──────────┐         │
│  │ 🤖 LLM   │────▶│ 🔧 Tool  │         │
│  │Pesquisador│     │web_search│         │
│  └──────────┘     └──────────┘         │
│       │                   │             │
│       │                   ▼             │
│       │             ┌──────────┐        │
│       │             │ ❓ Cond.  │        │
│       │             │tem_len>100│       │
│       │             └──────────┘        │
│       │              │        │         │
│       │             Sim      Não        │
│       │              │        │         │
│       │              ▼        └──▶ volta │
│       │        ┌──────────┐    ao LLM   │
│       │        │ ✅ Aprovar│             │
│       │        └──────────┘             │
│       │              │                  │
│       │              ▼                  │
│       │        ┌──────────┐             │
│       └───────▶│ 🔚 Fim   │             │
│                └──────────┘             │
│                                         │
│  [Adicionar Step] [Exportar YAML]       │
└─────────────────────────────────────────┘
```

### 2. Editor YAML (Toggle)

```
┌─────────────────────────────────────────┐
│  YAML Editor — Pipeline de Análise      │
├─────────────────────────────────────────┤
│                                         │
│  versao: 1                              │
│  nome: "Pipeline de Análise"            │
│  entrypoint: passo_1                    │
│                                         │
│  passos:                                │
│    passo_1:                             │
│      tipo: llm                          │
│      agente: pesquisador                │
│      prompt: "Pesquise sobre {{tema}}"  │
│      proximo: passo_2                   │
│    passo_2:                             │
│      tipo: tool                         │
│      ferramenta: web_search             │
│      args:                              │
│        query: "{{passo_1.resultado}}"   │
│      proximo: passo_3                   │
│                                         │
│  ✅ YAML válido                         │
│                                         │
│  [Sincronizar com Visual]               │
└─────────────────────────────────────────┘
```

### 3. Modal "Adicionar Step"

```
┌─────────────────────────────────────────┐
│  Adicionar Step                         │
├─────────────────────────────────────────┤
│                                         │
│  Tipo:                                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐│
│  │ 🤖 LLM   │ │ 🔧 Tool  │ │ ❓ Cond. ││
│  └──────────┘ └──────────┘ └──────────┘│
│  ┌──────────┐ ┌──────────┐ ┌──────────┐│
│  │ ✅ Aprovar│ │ 🚧 Gate  │ │ 🔚 Fim  ││
│  └──────────┘ └──────────┘ └──────────┘│
│                                         │
│  Nome: [pesquisador________]            │
│  Agente: [▼ Pesquisador   ]            │
│  Prompt: [________________]             │
│          [________________]             │
│                                         │
│  [Cancelar]  [Adicionar]                │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Canvas do Builder
- **Tipo:** Área de arrastar e soltar
- **Background:** Grade pontilhada
- **Zoom:** Pinça ou botões +/- (50%-200%)
- **Pan:** Arrastar fundo ou setas do teclado

### Cards de Step
- **Tipo:** Retângulo com borda arredondada
- **Cores por tipo:** LLM (azul), Tool (verde), Condition (amarelo), Approval (roxo), Gate (vermelho), End (cinza)
- **Ícone:** Lucide icon no canto superior esquerdo
- **Título:** Nome do step
- **Subtítulo:** Descrição resumida

### Conexões
- **Tipo:** Seta entre cards
- **Estilo:** Linha sólida (conexão normal), tracejada (condicional)
- **Cor:** Cinza padrão, verde (sim), vermelho (não)
- **Arrastar:** Clique e arraste de um card para outro

### Toolbar
- **Posição:** Topo direito
- **Botões:** Adicionar Step, Zoom In/Out, Exportar YAML, Importar YAML, Sincronizar

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Título | "Workflow Builder" |
| Toggle | "Modo Visual" / "Modo YAML" |
| Adicionar | "Adicionar Step" |
| Exportar | "Exportar YAML" |
| Importar | "Importar YAML" |
| Sincronizar | "Sincronizar com {modo}" |
| Válido | "✅ YAML válido" |
| Inválido | "❌ YAML inválido: {erro}" |
| Step LLM | "Chamar LLM" |
| Step Tool | "Chamar Ferramenta" |
| Step Condition | "Condição" |
| Step Approval | "Aprovação" |
| Step Gate | "Validação" |
| Step End | "Fim" |

---

**Interface visual e YAML. Score: 9/10.**
