# Interface: SSE Streaming

> Como o usuário vê respostas em tempo real.

---

## Visão do Leigo

> "O agente vai escrevendo a resposta na sua frente, igual um WhatsApp."

---

## Fluxo de Uso

### 1. Chat com Streaming

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Explique o plano Pro"        │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ ● ● ●  Assistente está digitando...││
│  └─────────────────────────────────────┘│
│                                         │
│  (1 segundo depois)                     │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ O plano Pro é ideal para empresas   ││
│  │ que precisam de...                  ││
│  └─────────────────────────────────────┘│
│                                         │
│  (textos aparecendo caractere a         │
│   caractere)                            │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ O plano Pro é ideal para empresas   ││
│  │ que precisam de alta performance.   ││
│  │                                     ││
│  │ Inclui:                             ││
│  │ • 100.000 tokens/mês                ││
│  │ • 10 agentes simultâneos            ││
│  │ • Cache de respostas                ││
│  │ • Suporte prioritário               ││
│  │                                     ││
│  │ Valor: R$ 97/mês                    ││
│  │                                     ││
│  │ Deseja ver detalhes ou começar      ││
│  │ um teste grátis?                    ││
│  └─────────────────────────────────────┘│
│                                         │
│  ✅ Cache hit (resposta economizada)    │
│                                         │
│  [Digite sua mensagem...]  [Enviar]     │
└─────────────────────────────────────────┘
```

### 2. Indicador de Progresso

```
┌─────────────────────────────────────────┐
│  Pipeline de Conteúdo                   │
├─────────────────────────────────────────┤
│                                         │
│  📋 Pesquisador ████████████ 100%       │
│  ✍️ Redator     ████████░░░░  67%       │
│  🔍 Revisor     ░░░░░░░░░░░░   0%       │
│                                         │
│  ─────────────────────────────────────  │
│                                         │
│  ✍️ Redator está digitando...           │
│  "A inteligência artificial generativa  │
│   é uma das tecnologias mais..."        │
│                                         │
└─────────────────────────────────────────┘
```

### 3. Fallback (IE11)

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Explique o plano Pro"        │
│                                         │
│  [Processando... 🔵]                    │
│                                         │
│  (após 2 segundos, página recarrega)    │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ O plano Pro é ideal para empresas   ││
│  │ que precisam de alta performance.   ││
│  │ Inclui: 100k tokens, 10 agentes... ││
│  └─────────────────────────────────────┘│
│                                         │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Indicador "Digitando"
- **Tipo:** 3 dots pulsantes
- **CSS:** Animação `@keyframes pulse`
- **Cor:** Cinza (#999)
- **Posição:** Canto inferior esquerdo da mensagem
- **Desaparece:** Quando primeiro token chega

### Texto Aparecendo
- **Tipo:** Caractere a caractere
- **Velocidade:** Natural (aprox. 50ms por caractere)
- **Fonte:** Monospace (para não "pular")
- **Cursor:** Blinking pipe `|` no final

### Badge de Cache
- **Tipo:** Ícone verde 💚
- **Posição:** Abaixo da mensagem
- **Texto:** "Cache hit (resposta economizada)"
- **Aparece:** Quando resposta veio do cache

### Barra de Progresso (Workflows)
- **Tipo:** Barra horizontal
- **Cores:** Concluído (verde), em andamento (azul), aguardando (cinza)
- **Por agente:** Uma barra por agente no workflow

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Digitando | "{agente} está digitando..." |
| Processando | "Processando..." |
| Erro | "Erro ao processar: {descrição}" |
| Timeout | "Tempo esgotado. Tente novamente." |
| Rate limit | "Muitas requisições. Aguarde um momento." |
| Cache hit | "Cache hit (resposta economizada)" |
| Concluído | "Concluído" |
| Aguardando | "Aguardando..." |

---

**Interface fluida. Score: 9/10.**
