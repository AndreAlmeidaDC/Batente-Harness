# Interface: Cache LLM

> Como o usuário vê e controla o cache de respostas.

---

## Visão do Leigo

> "O sistema guarda respostas parecidas para não gastar tokens à toa."

---

## Fluxo de Uso

### 1. Chat — Resposta do Cache

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  Usuário: "Quanto custa o plano Pro?"   │
│                                         │
│  Agente: "O plano Pro custa R$ 97/mês.  │
│          Inclui: 100k tokens, 10        │
│          agentes, cache, suporte."      │
│                                         │
│  💚 Cache hit — resposta economizada    │
│     (0 tokens consumidos)               │
└─────────────────────────────────────────┘
```

### 2. Dashboard — Métricas de Cache

```
┌─────────────────────────────────────────┐
│  Dashboard — Métricas LLM              │
├─────────────────────────────────────────┤
│                                         │
│  📊 Hoje:                               │
│  ┌─────────────────────────────────────┐│
│  │ Tokens totais:     45.230           ││
│  │ Tokens economizados: 12.890 (28%)   ││
│  │ 💰 Economia: R$ 3,47               ││
│  │                                     ││
│  │ Cache hit rate: 62%                 ││
│  │ Respostas cacheadas: 156            ││
│  │ Respostas novas: 94                 ││
│  └─────────────────────────────────────┘│
│                                         │
│  📈 Últimos 7 dias:                     │
│  ┌─────────────────────────────────────┐│
│  │  [gráfico de barras]                ││
│  │  Seg: 35% | Ter: 42% | Qua: 58%   ││
│  │  Qui: 61% | Sex: 65% | Sáb: 52%   ││
│  │  Dom: 62%                           ││
│  └─────────────────────────────────────┘│
│                                         │
│  ⚙️ Configurações:                      │
│  ┌─────────────────────────────────────┐│
│  │ Cache ativo: [✅ Ligado]            ││
│  │ TTL: [▼ 1 hora]                     ││
│  │                                     ││
│  │ [Limpar cache deste tenant]         ││
│  │ [Limpar cache global] (Super Admin) ││
│  └─────────────────────────────────────┘│
│                                         │
└─────────────────────────────────────────┘
```

### 3. StatusBadge no Chat

```
┌─────────────────────────────────────────┐
│  Chat com Assistente de Vendas          │
├─────────────────────────────────────────┤
│                                         │
│  [🟢 Cache ativo] [🔄 62% hit rate]    │
│                                         │
│  Usuário: "Quanto custa o plano Pro?"   │
│                                         │
│  Agente: "O plano Pro custa R$ 97/mês..."│
│                                         │
│  💚 Cache hit (0 tokens)                │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Badge "Cache ativo"
- **Tipo:** Pill verde com ícone
- **Posição:** Canto superior esquerdo do chat
- **Texto:** "Cache ativo" ou "Cache inativo"
- **Cor:** Verde (ativo), Cinza (inativo)

### Métricas no Dashboard
- **Tipo:** Cards numéricos
- **Layout:** Grid 2x2
- **Cards:** Tokens totais, Tokens economizados, Hit rate, Economia R$
- **Gráfico:** Barra 7 dias (Highcharts ou CSS)

### Botão "Limpar cache"
- **Tipo:** Botão vermelho outline
- **Confirmação:** Modal "Tem certeza?"
- **Escopo:** Tenant (meu) ou Global (Super Admin)

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Badge ativo | "Cache ativo" |
| Badge inativo | "Cache inativo" |
| Hit | "Cache hit — resposta economizada" |
| Miss | "Cache miss — buscando na API..." |
| Tokens economizados | "Tokens economizados: {n} ({p}%)" |
| Economia | "Economia: R$ {valor}" |
| Limpar | "Limpar cache deste tenant" |
| Confirmar | "Tem certeza? Isso vai limpar todas as respostas cacheadas." |

---

**Interface informativa. Score: 9/10.**
