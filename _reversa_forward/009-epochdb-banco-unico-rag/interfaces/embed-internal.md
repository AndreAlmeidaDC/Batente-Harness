# Interface — `POST /internal/embed` (app, contrato do embedder proxy)

> Feature: `009-epochdb-banco-unico-rag` · M04 (B2), revisão 2026-10-07
> Tipo: HTTP interno (rede `backend` somente — **nunca** exposto no host/frontend)
> Cliente: `EmbedderRemoto` (`rag/services/embedder_proxy.py`, injetado nas instâncias do epochdb pelo `epochdb_server`)
> Servidor: view Django nova em `rag/views_internal.py` + rota `rag/urls.py`

## 1. Request

```
POST /internal/embed/
Content-Type: application/json
X-Embed-Token: <RAG_EMBED_TOKEN>          # dev: opcional; produção (DEBUG=False): obrigatório
```

```json
{
  "tenant": "<uuid-ou-slug-do-tenant>",
  "textos": ["chunk 1", "chunk 2"],
  "consulta": false,
  "agent_template_id": "<uuid-opcional>",
  "session_id": "<uuid-opcional>",
  "index_fingerprint": "<fingerprint-opcional>"
}
```

| Campo | Tipo | Requisito |
|-------|------|-----------|
| `tenant` | string | Obrigatório — resolve config e política da empresa/tenant; segredo não é recebido no request |
| `textos` | list[str] | Obrigatório, 1..64 itens; cada item ≤ 32k chars |
| `consulta` | bool | Obrigatório — `true` para embedding de query (padrão do legado) |
| `agent_template_id` | string | Opcional para ingestão/recuperação atribuível a um agente; deve pertencer ao tenant |
| `session_id` | string | Opcional para memória privada da sessão; deve pertencer ao tenant/agente informados |
| `index_fingerprint` | string | Opcional; quando informado, deve corresponder ao modelo/tarefa/dimensão do índice consultado |

## 2. Response

```json
{
  "vetores": [[0.012, ...], [0.034, ...]],
  "provedor": "local",
  "modelo": "modelo-resolvido",
  "dim": 1024,
  "fingerprint": "sha256:..."
}
```

| Cenário | Status | Body |
|---------|--------|------|
| Sucesso | `200` | `vetores` (mesma ordem de `textos`), `provedor`, `modelo`, `dim` e `fingerprint` coerentes com o índice |
| Sem `RAG_EMBED_TOKEN` fora de DEBUG (fail-closed, M04) | `503` | `{"erro": "token_nao_configurado"}` |
| Token inválido (quando `RAG_EMBED_TOKEN` setado) | `403` | `{"erro": "token_invalido"}` |
| Gemini bloqueado pela política efetiva | `403` | `{"erro": "provedor_nao_autorizado"}`; nenhuma chamada externa é feita |
| Escopo agente/sessão inválido para o tenant | `403` | `{"erro": "escopo_invalido"}` |
| Modelo/fingerprint incompatível com o índice | `409` | `{"erro": "indice_incompativel", "reindexacao_necessaria": true}` |
| Modelo falhou (provedor autorizado indisponível) | `502` | `{"erro": "provedor_indisponivel"}` — `RemoteEmbedder` propaga como transitório |
| Corpo inválido / lote grande demais | `400` | `{"erro": "<detalhe>"}` |

## 3. Semântica

- **Implementação**: view fina → `rag.services.politica_modelos.decidir_envio` → `rag/embeddings.gerar_embeddings(...)`; política corporativa `PoliticaProcessamentoExterno` é fail-closed (sem registro, `habilitado=False` ou provedor fora da lista → nega; agente/tenant não sobrepõe [RN-02]) e a negação acontece **antes** de vault ou rede. Modelo local é padrão. Gemini só é chamado quando plataforma e empresa/tenant permitem.
- **Custódia**: credencial vem do vault/app depois da decisão positiva; nenhuma chave em `TenantRagConfig` em texto, request, response ou log. EpochDB nunca vê segredo.
- **Egress**: qualquer saída para Gemini acontece no app, após autorização; EpochDB fica só na rede `backend` e sem egress.
- **Auditoria**: registrar decisão, provedor/modelo, fingerprint, IDs tenant/agente/sessão, latência e status; não registrar textos ou credenciais em logs/traces padrão.
- **Idempotência**: puro cálculo, sem efeito colateral — reenviar lote é seguro.
- **Timeout**: `EmbedderRemoto` aguarda 30s (1º encode baixa/cacheia o modelo local).

## 4. Modos

| Modo | Quem chama | Transporte |
|------|-----------|------------|
| Servidor (`EPOCHDB_URL` setada) | `EmbedderRemoto` no processo `epochdb_server` | HTTP p/ `http://app:8000` (env `RAG_EMBED_URL`) |
| Embarcado (`EPOCHDB_URL` vazia — dev/teste) | `EmbedderDireto` | chamada direta em processo (sem HTTP), usando o mesmo resolvedor de política |
