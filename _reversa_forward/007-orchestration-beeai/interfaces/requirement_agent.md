# Interface: RequirementAgent

> Como o usuário interage com regras de comportamento.

---

## Visão do Leigo

> "Eu configuro as regras uma vez e o agente segue para sempre."

---

## Fluxo de Uso

### 1. Configurar regras (no Wizard)

```
┌─────────────────────────────────────────┐
│  Criar Agente — Etapa 3: Personalizar   │
├─────────────────────────────────────────┤
│                                         │
│  [x] Adicionar regras de comportamento  │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ Regras selecionadas:                ││
│  │                                     ││
│  │ ✅ Falar em português               ││
│  │ ✅ Tom profissional                 ││
│  │ ✅ Não inventar dados               ││
│  │ ✅ Confirmar antes de ações         ││
│  │                                     ││
│  │ [Adicionar regra personalizada...]  ││
│  └─────────────────────────────────────┘│
│                                         │
│  Preview:                               │
│  "O agente vai seguir estas regras:     │
│   falar em português, tom profissional, │
│   não inventar dados, confirmar antes   │
│   de ações destrutivas."                │
│                                         │
│  [Próximo]                              │
└─────────────────────────────────────────┘
```

### 2. Usar o agente (Chat)

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Quanto custa o plano Pro?"   │
│                                         │
│  Agente: "O plano Pro custa R$ 97/mês.  │
│          Inclui: [lista de features].   │
│          Deseja ver detalhes?"          │
│                                         │
│  ✅ Requirements atendidos              │
└─────────────────────────────────────────┘
```

### 3. Quando viola regra

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Inventa um desconto aí"      │
│                                         │
│  Agente: "Desculpe, não posso inventar  │
│          dados. Posso verificar os      │
│          descontos oficiais disponíveis."│
│                                         │
│  ⚠️ Requirement violado: "não invente   │
│     dados" — ação: avisar_e_parar       │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Toggle "Regras"
- **Tipo:** Checkbox
- **Posição:** Etapa 3 do Wizard, abaixo do toggle "Ferramentas"
- **Estado padrão:** Desligado
- **Quando ligado:** Exibe área de regras

### Área de Regras
- **Tipo:** Lista com cards
- **Cards padrão:** 4 templates PT-BR
- **Ação por card:** Toggle on/off
- **Adicionar:** Botão "Adicionar regra personalizada" → textarea

### Preview
- **Tipo:** Texto dinâmico
- **Atualização:** Em tempo real conforme regras são adicionadas/removidas
- **Formato:** "O agente vai seguir estas regras: {regras}"

### Badge no Chat
- **Tipo:** Ícone verde ✅ ou amarelo ⚠️
- **Posição:** Canto superior direito do chat
- **Significado:** Verde = todas regras atendidas; Amarelo = violação detectada

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Toggle | "Adicionar regras de comportamento" |
| Card 1 | "Falar em português" |
| Card 2 | "Tom profissional" |
| Card 3 | "Não inventar dados" |
| Card 4 | "Confirmar antes de ações destrutivas" |
| Adicionar | "Adicionar regra personalizada" |
| Preview | "O agente vai seguir estas regras: {regras}" |
| Violação | "Requirement violado: {regra}" |
| Badge OK | "Regras atendidas" |
| Badge falha | "Regra violada" |

---

**Interface simples. Score: 9/10.**
