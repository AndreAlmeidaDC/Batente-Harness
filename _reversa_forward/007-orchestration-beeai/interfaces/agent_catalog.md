# Interface: Agent Catalog

> Como o usuário descobre e usa templates de agentes.

---

## Visão do Leigo

> "É tipo uma loja de apps — eu busco, vejo rating e clico em 'Usar'."

---

## Fluxo de Uso

### 1. Sidebar "Explorar Catálogo"

```
┌─────────────────────────────────────────┐
│  Criar Agente                           │
├──────────────┬──────────────────────────┤
│  Sidebar     │  Conteúdo Principal       │
│              │                          │
│  🔍 Buscar   │  Etapa 1: Nome e Tipo    │
│  [________]  │                          │
│              │  Nome: [____________]     │
│  Categorias: │  Tipo: [▼ Assistente]    │
│  [vendas]    │                          │
│  [suporte]   │                          │
│  [dados]     │                          │
│              │                          │
│  ⭐ Mais     │                          │
│  populares:  │                          │
│              │                          │
│  ┌────────┐  │                          │
│  │📊 Anal.│  │                          │
│  │Dados   │  │                          │
│  │⭐ 4.8  │  │                          │
│  │⬇️ 234  │  │                          │
│  │[Usar]  │  │                          │
│  └────────┘  │                          │
│              │                          │
│  ┌────────┐  │                          │
│  │💬 Supe.│  │                          │
│  │Cliente │  │                          │
│  │⭐ 4.6  │  │                          │
│  │⬇️ 189  │  │
│  │[Usar]  │  │                          │
│  └────────┘  │                          │
│              │                          │
│  ┌────────┐  │                          │
│  │🏢 Vend.│  │                          │
│  │Pro     │  │                          │
│  │⭐ 4.5  │  │                          │
│  │⬇️ 156  │  │                          │
│  │[Usar]  │  │                          │
│  └────────┘  │                          │
│              │                          │
│  [Ver mais →]│                          │
└──────────────┴──────────────────────────┘
```

### 2. Página "Explorar Catálogo" (Completa)

```
┌─────────────────────────────────────────┐
│  Explorar Catálogo de Agentes           │
├─────────────────────────────────────────┤
│                                         │
│  🔍 Buscar: [________________] [Buscar] │
│                                         │
│  Filtros:                               │
│  Nível: [Todos ▼]  Tags: [vendas] [x]  │
│  Ordenar: [Mais populares ▼]            │
│                                         │
│  Resultados: 12 agentes encontrados     │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ 📊 Analista de Dados                ││
│  │ "Agente especializado em análise    ││
│  │  de dados com gráficos e relatórios"││
│  │                                     ││
│  │ Tags: [dados] [análise] [gráficos]  ││
│  │ ⭐ 4.8 (234 downloads)              ││
│  │ Nível: Corporativo                  ││
│  │                                     ││
│  │ [Usar este agente]  [Ver detalhes]  ││
│  └─────────────────────────────────────┘│
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ 💬 Suporte ao Cliente               ││
│  │ "Agente de atendimento com workflow ││
│  │  de aprovação e escalação"          ││
│  │                                     ││
│  │ Tags: [suporte] [atendimento]       ││
│  │ ⭐ 4.6 (189 downloads)              ││
│  │ Nível: Público                      ││
│  │                                     ││
│  │ [Usar este agente]  [Ver detalhes]  ││
│  └─────────────────────────────────────┘│
│                                         │
│  [← Anterior]  Página 1 de 2  [Próximo→]│
└─────────────────────────────────────────┘
```

### 3. Modal "Usar este agente"

```
┌─────────────────────────────────────────┐
│  Usar: Analista de Dados                │
├─────────────────────────────────────────┤
│                                         │
│  Configurações do agente:               │
│                                         │
│  Nome: [Meu Analista de Dados_____]     │
│  Descrição: [_____________________]     │
│                                         │
│  Blueprint: ✅ Configurado              │
│  Ferramentas: ✅ 3 ferramentas          │
│  Regras: ✅ 2 regras                    │
│                                         │
│  [Cancelar]  [Criar agente]             │
└─────────────────────────────────────────┘
```

### 4. Exportar/Importar

```
┌─────────────────────────────────────────┐
│  Exportar Agente                        │
├─────────────────────────────────────────┤
│                                         │
│  Agente: Analista de Dados              │
│                                         │
│  Formato JSON:                          │
│  ┌─────────────────────────────────────┐│
│  │ {                                   ││
│  │   "versao": 1,                      ││
│  │   "agente": {                       ││
│  │     "nome": "Analista de Dados",    ││
│  │     "descricao": "...",             ││
│  │     "blueprint": {...},             ││
│  │     "ferramentas": [...],           ││
│  │     "regras": [...]                 ││
│  │   }                                 ││
│  │ }                                   ││
│  └─────────────────────────────────────┘│
│                                         │
│  [Copiar JSON]  [Download .json]        │
└─────────────────────────────────────────┘
```

---

## Componentes de UI

### Card de Agente
- **Tipo:** Card com borda
- **Ícone:** Lucide icon (configurável)
- **Título:** Nome do agente
- **Descrição:** Até 2 linhas
- **Tags:** Pills coloridas
- **Rating:** Estrelas + número
- **Downloads:** Ícone + número
- **Nível:** Badge (Público=verde, Corporativo=azul, Departamento=amarelo, Privado=cinza)

### Busca
- **Tipo:** Input com ícone de lupa
- **Busca:** Full-text em nome, descrição, tags
- **Debounce:** 300ms

### Filtros
- **Tipo:** Dropdowns e pills
- **Nível:** Todos, Público, Corporativo, Departamento, Privado
- **Tags:** Pills removíveis
- **Ordenação:** Mais populares, Melhor avaliados, Mais recentes

---

## Textos PT-BR

| Elemento | Texto |
|----------|-------|
| Título | "Explorar Catálogo de Agentes" |
| Busca | "Buscar agentes..." |
| Filtro nível | "Nível" |
| Filtro tags | "Tags" |
| Ordenar | "Ordenar por" |
| Populares | "Mais populares" |
| Avaliados | "Melhor avaliados" |
| Recentess | "Mais recentes" |
| Usar | "Usar este agente" |
| Detalhes | "Ver detalhes" |
| Exportar | "Exportar Agente" |
| Importar | "Importar Agente" |
| Criar | "Criar agente" |
| downloads | "{n} downloads" |
| Rating | "⭐ {n}" |

---

**Interface de marketplace. Score: 9/10.**
