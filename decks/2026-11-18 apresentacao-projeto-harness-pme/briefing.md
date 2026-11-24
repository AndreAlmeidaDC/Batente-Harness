# Briefing: Harness Base PME
**Fonte:** _tema.md (texto) — decks/2026-11-18 apresentacao-projeto-harness-pme/references/_tema.md
**Data da extração:** 2026-11-18
**Tipo:** texto

## Essência em uma frase
Harness Base PME é uma plataforma multi-tenant de agentes no-code que permite empresas pequenas e médias criar, configurar e operar colaboradores digitais (agentes de IA) com governança, controle de custos, retenção de dados por cliente e implantação pronta para produção.

## Conceitos-chave (candidatos a slide)

1. **Plataforma multi-tenant de agentes no-code** — o que é, para quem, por quê — sugestão visual: `capa`
2. **Arquitetura de apps (domínios coesos)** — agente_runtime, billing_byok, ferramentas, interface_no_code, multi_tenant, skills, contexto, memoria, rag, auditoria, observabilidade — sugestão visual: `d3-fluxo` ou `comparacao`
3. **17 provedores LLM + 3 de plataforma (BYOK)** — roteador com retry 503/429/500, custo logado, vault de segredo de tenant — sugestão visual: `metricas`
4. **60 presets MCP (incluindo verticais BR)** — bridges MCP e A2A, Tools REST — sugestão visual: `d3-fluxo`
5. **Grafo de execução ReAct com trace completo** — live_status, steps de RAG/LLM/Tool/Gate, sanfona por mensagem — sugestão visual: `d3-fluxo`
6. **RAG híbrido com EpochDB (banco único)** — vetor + grafo, filtro tenant_id, contexto injetado no system message — sugestão visual: `comparacao`
7. **Política de IA: canvas único + gate de publicação + enforcement fail-closed** — 10 seções, LGPD + PL 2338, sem política = tudo bloqueado — sugestão visual: `d3-fluxo`
8. **Governança e compliance (LGPD + PL 2338)** — anonimização, retenção por tenant (7 tabelas), score de conformidade, dry_run — sugestão visual: `metricas`
9. **Observabilidade (OTEL)** — métricas, compliance, evals, classificação de risco, spans sem prompt/resposta — sugestão visual: `d3-fluxo`
10. **Chat profissional** — input fluido, polling 2s, markdown, retry, RAG conectado, logs Celery — sugestão visual: `d3-fluxo`
11. **Deploy e produção (hardening)** — Docker, migrations one-shot, celery-beat, healthcheck /health/, WhiteNoise, smoke release — sugestão visual: `timeline`
12. **CTA: comece com a Empresa Demo** — login demo/admin123, servidor 127.0.0.1:8000 — sugestão visual: `capa` ou `encerramento`

## Dados e números
- 17 provedores LLM BYOK + 3 de plataforma
- 60 presets MCP (mcp_hub/presets/)
- 7 tabelas de retenção por tenant (incluindo SessionIO/session_io)
- 136/136 arquivos de teste verdes (ciclo Reversa fechado 2026-10-02)
- 1385 testes
- 9 specs SDD (_reversa_sdd/sdd/)
- 90 ações (_reversa_forward/003-motor-de-agentes/actions.md)
- Servidor: 127.0.0.1:8000 · Login: demo / admin123
- Healthcheck: GET /health/ → 200 com status/versão
- Polling de chat: 2s com barra de processamento animada
- Retry LLM: 3 tentativas com backoff (503/429/500)

## Trechos de código emblemáticos
```python
# Roteador LLM com injeção de dependência (leve)
class RoteadorLLM:
    def __init__(self, vault: Vault | None = None) -> None:
        self._vault = vault or obter_adaptador_vault()
```
```python
# Estado tipado do grafo (TypedDict) — LangGraph descarta chaves não declaradas
politica_ia declarada em EstadoReact
```
```python
# Enforcement fail-closed — sem política ativa ⇒ tudo bloqueado
PoliticaIAGateMiddleware
```

## Narrativa sugerida
**Arco:** problema (PMEs não conseguem operar IA com governança) → solução (Harness Base PME) → como funciona (arquitetura, agentes, RAG, MCP) → resultados (1385 testes, 136 arquivos, conformidade LGPD/PL 2338) → CTA (Empresa Demo, 127.0.0.1:8000).

## Lacunas
- Não há métricas de performance (latência, throughput) quantificadas na fonte.
- Não há capturas de tela da UI no-code para usar como referência visual direta.
- O usuário pode querer adicionar casos de uso reais de clientes.

## Estilo solicitado
Sofisticado, com elementos 3D gráficos interativos e animados (D3.js), tema claro (`light-minimal`), cor principal `#0f766e` (verde esmeralda do mock de front-end), fonte `Inter` + `Material Symbols Outlined`. Cada animação entra com coreografia e fica em loop perpétuo (regra zero do Mira).
