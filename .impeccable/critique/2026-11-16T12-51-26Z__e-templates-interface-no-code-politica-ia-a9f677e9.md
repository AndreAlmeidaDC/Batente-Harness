---
target: Política de IA (wizard 10 etapas + painel)
total_score: 22
max_score: 40
na_heuristics: 
p0_count: 2
p1_count: 3
target_identity: "file:/home/eliezer/Documentos/Projetos/harness-pme/harness-pme/interface_no_code/templates/interface_no_code/politica_ia"
timestamp: 2026-11-16T12-51-26Z
slug: e-templates-interface-no-code-politica-ia-a9f677e9
---
# Crítica UX — Política de IA (wizard de 10 etapas + painel)

**Method: dual-agent (A: `ses_e2417a698ffeUIjQc5YteLYJWh` · B: `ses_e2417a692ffeo57mpStxnLAKiz`)**

## Design Health Score

| # | Heurística | Nota | Problema-chave |
|---|-----------|------|---------------|
| 1 | Visibilidade do status do sistema | 2 | Só `Etapa X/10` no topo (oculto abaixo de `sm`); sem indicador de rascunho salvo por etapa |
| 2 | Correspondência com o mundo real | 3 | Explainers PT-BR excelentes, mas vaza identificador técnico ao admin (`limpar_retidos`, `is_system=True`) |
| 3 | Controle e liberdade do usuário | 2 | "Anterior" e "Voltar ao painel" existem; sem salvar-e-sair, sem cancelar — e um GET silenciosamente cria rascunho |
| 4 | Consistência e padrões | 3 | 10 templates estruturalmente idênticos; quebrado por `bg-success` inexistente e inversão h4→h3 |
| 5 | Prevenção de erros | 2 | Validações server-side e defaults fail-closed; publicar é 1 clique, sem confirmação nem diff |
| 6 | Reconhecimento vs. memorização | 2 | Rascunho re-renderiza salvo, mas sem mapa de etapas: reentrada sempre volta à etapa 1 |
| 7 | Flexibilidade e eficiência | 1 | Somente navegação sequencial; atalho único = URL direta, invisível |
| 8 | Design estético e minimalista | 3 | Cartões contidos, hierarquia limpa; 8 grids de checkbox idênticos geram monotonia |
| 9 | Recuperação de erros | 1 | Erro = flash âmbar `role="status"`, contraste ≈2,4:1 (falha AA), zero erro inline por campo |
| 10 | Ajuda e documentação | 3 | Cada etapa tem caixa de racional com consequências concretas; sem glossário de A2A/ISO 42001 |
| | **Total** | **22/40** | **Aceitável (55%) — UI bonita, sub-instrumentada** |

## Veredito de especificidade de design

**Avaliação LLM:** Autorado para este produto — cada etapa carrega conteúdo de domínio real (níveis de risco PL 2338, "Provedores, não modelos… vazio = fail-closed", circuit breaker A2A, scan estático de SKILL.md, "não há revisão por LLM: geração determinística"). Trocar este wizard por qualquer outro SaaS exigiria reescrever todo texto. O chrome (cards, botões, grids) é Tailwind genérico, mas o conteúdo não é substituível. Reserva: o copy vaza internals de implementação na UI.

**Varredura determinística (detector):** 2 achados, ambos em `base.html` — `overused-font` (primária: inter) e `flat-type-hierarchy` (h1/h2 ambos 16px, razão 1,00:1 vs. alvo 1,25:1). Sem falso-positivos. O detector não pegou nenhum dos P0 abaixo — `bg-success` inexistente e stepper ausente são achados de classe semântica/tokens, fora do alcance do scan de markup. O `flat-type-hierarchy` corrobora fracamente a inversão de títulos encontrada nos passos.

**Overlays:** não há — visualização no navegador pulpa: nenhuma ferramenta de automação de navegador exposta neste harness.

## Impressão geral

O fluxo abre muito bem (estado vazio fail-closed como design de primeira classe, caixas de racional que ensinam o modelo de segurança) e termina mal: o CTA final usa tokens de cor que não existem no tema, então o botão mais importante do produto renderiza como botão default de browser. Não há arquitetura de progresso em 10 telas — o usuário carrega o mapa na cabeça. É um wizard de compliance com craft visual acima da média e ergonomia de fluxo abaixo dela.

## O que está funcionando

1. **Caixas de racional por etapa** — "Desmarcar = bloqueado (fail-closed)", "se uma tool está nas duas listas, fica bloqueada": ajuda autoral de domínio, não filler de categoria.
2. **Documento determinístico como artefato final** — prometer explicitamente "sem revisão por LLM" é exatamente o sinal de confiança que audiência de compliance precisa.
3. **Estado vazio fail-closed** — nomeia a postura, as consequências e a próxima ação em 3 linhas em vez de "Nenhum dado ainda".

## Problemas prioritários

**1. [P0] CTA de publicação e badge de status usam tokens de cor inexistentes**
- **Por que importa:** `bg-success text-on-success` (`passo_publicacao.html:38`) e `bg-success/10 text-success` (`detalhe.html:73`) não existem no tema (`base.html` só define `success-vibrant`; `on-success` aparece 1x no repo). O pico de uma jornada de 10 etapas vira botão default e a pill "Ativa" do histórico perde a cor.
- **Correção:** trocar por `bg-success-vibrant` / `text-success-vibrant` ou definir os tokens uma vez no config.
- **Comando sugerido:** `/impeccable polish`

**2. [P0] Sem stepper/arquitetura de progresso nas 10 etapas**
- **Por que importa:** o único indicador é `Etapa X/10` (escondido em mobile) — sem nomes de etapa, sem estado concluído, sem pulo. Em fluxo LGPD/PL 2338 isso é ansiedade + carga de memória trabalhando.
- **Correção:** partial `stepper.html` com `<ol>`, `aria-current="step"`, checkmark nas concluídas e links para etapas já visitadas (a view já calcula `etapa_indice`; expor `ETAPAS` no context).
- **Comando sugerido:** `/impeccable layout`

**3. [P1] Sem affordance de retomada do rascunho**
- **Por que importa:** quem parou na etapa 6 só tem "Nova versão" → etapa 1 e "Publicar rascunho" → etapa 10; precisa refazer 5 saves. O rascunho existe no DB mas é invisível como progresso.
- **Correção:** botão primário "Continuar rascunho — etapa N de 10" + marcas de conclusão no stepper.
- **Comando sugerido:** `/impeccable onboard`

**4. [P1] Feature invisível no mobile** — o link "Politica de IA" foi adicionado só à sidebar desktop (`base.html:191-194`); o drawer mobile (`base.html:296-301`) segue sem ele. Em telefone, a governança inteira não tem entrada de navegação.
- **Correção:** link espelhado após "Governanca" no drawer + `aria-expanded`/`aria-controls` no toggle.
- **Comando sugerido:** `/impeccable adapt`

**5. [P1] Associação de label quebrada + badge de status vazio** — `<label>` sem `for` e sem envolver o controle (`passo_conformidade.html:48,58`, `passo_lgpd.html:48`, `passo_plugins.html:47,56`, `passo_skills.html:56`, `passo_a2a.html:64`); e `{{ p.get_ativo_display }}` (`detalhe.html:74`) não existe — `ativo` é `BooleanField` sem `choices`, então a coluna Status renderiza pill vazia.
- **Correção:** `for`/`id` em todo label; `{% if p.ativo %}Ativa{% else %}Inativa{% endif %}`.
- **Comando sugerido:** `/impeccable harden`

## Red flags de persona

- **Jordan (primeira vez):** dois títulos competindo na etapa 1 (`Etapa 1/10` na barra vs. `h2` "Conformidade e propósito"); sem mapa das outras 9 etapas, não sabe que o documento só aparece no passo 10; cada save é silencioso — nunca descobre que existe rascunho; termina num botão sem estilo e sem confirmação ("terminei?").
- **Sam (acessibilidade):** selects/textarea anunciados sem nome (labels órfãs); ring de foco nos checkboxes sem largura (`focus:ring-primary` → nunca renderiza); ordem de títulos h2→h4 quebra navegação por seção; erros em `role="status"` âmbar 2,4:1; coluna Status do histórico silenciosa.
- **Casey (mobile distraído):** drawer sem entrada de Política de IA; progresso escondido abaixo de `sm`; ~20 checkboxes empilhados numa coluna com "Salvar e continuar" vários screens abaixo e nenhum caminho de retomada.

## Observações menores

- GET ocioso cria linha de rascunho → polui "Histórico de versões" com descartes (`views_ia.py:51-56`).
- `etapa_proxima` calculado e nunca renderizado; loop placeholder morto em `passo_conformidade.html:44-46`.
- Checkboxes de risco-invertido ("Rede externa permitida", "A2A habilitado") têm a mesma aparência dos protetores — nenhum sinal visual de que marcar remove uma trava.
- Colisões de ícone: Skills usa `plugin` (sidebar usa `school`), A2A usa `hub` (do MCP), tools usa `build` (de Ferramentas).
- Texto `text-[10px]`/`11px` em KPIs e helpers — ilegível para audiência de compliance; `<pre>` do documento sem `max-height` empurra o histórico para fora da dobra.
- Nav com 3 entradas de governança sem fronteira declarada (LGPD → `compresa_portal`, etapa "Dados e retenção (LGPD)", Governanca).

## Perguntas provocativas

1. Se o artefato inteiro é um documento determinístico gerado de ~40 flags, por que paginar 10 telas sequenciais em vez de uma tela única de política com navegação por seção e preview ao vivo?
2. O estado mais seguro do produto (fail-closed) está estilizado como alarme âmbar — o produto está repreendendo o admin pelo default, ou deveria ler "Protegido: nada externo é permitido ainda"?
3. Publicar é 1 clique, sem diff contra a versão ativa — qual é a história de recuperação quando um rascunho pela metade sobrescreve uma política funcionando?
