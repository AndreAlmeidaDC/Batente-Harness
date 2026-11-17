# Regression Watch — memoria_agentica (011-memoria-agentica)

> Feature: `011-memoria-agentica` — Memória Agêntica de Longo Prazo

## Observações

Nenhuma regra 🟢 do `_reversa_sdd/domain.md` foi modificada ou removida por esta feature. Todas as mudanças são aditivas. Conforme a política do `reversa-coding`, regras originalmente 🟡 ou 🔴 vão para observações sem peso de regressão.

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|------------------------------|---------------------|-------------------|
| W-001 | `_reversa_sdd/memoria_agentica/design.md#EpochAdapter` | `propose()` deve ser two-phase commit nativo com `SymbolicValidator` opt-in | Execução de testes de unidade | `propose()` não retorna `{"status":"APPROVED","memory_id":...}` |
| W-002 | `_reversa_sdd/memoria_agentica/design.md#resolver_escopo` | `resolver_escopo` deve retornar exatamente um nível de escopo | Execução de testes de isolamento | Mais de um escopo preenchido ou nenhum |
| W-003 | `_reversa_sdd/memoria_agentica/design.md#Gate fail-closed` | Sem política de IA ativa ⇒ `injetar_contexto` retorna vazio | Execução de testes de gate | Memória lida/gravada sem política ativa |
| W-004 | `_reversa_sdd/memoria_agentica/design.md#supersede` | `supersede()` não nativo — implementar por app (`_deleted` + `remember`) | Execução de testes de reversibilidade | Antigo não marcado como `_deleted` ou novo não criado com `superseded_by` |
| W-005 | `_reversa_sdd/memoria_agentica/design.md#entity_graph`/`get_entity` | Não disponíveis no `RemoteEpochDB` síncrono; usar `query`+`multi_hop` | Execução de testes em modo remoto | Chamada direta a `entity_graph`/`get_entity` no remoto síncrono |
| W-006 | `_reversa_sdd/memoria_agentica/design.md#limites da API` | Sem paginação nativa (teto 10.000 itens); score não público | Execução de testes de listagem | Mais de 10.000 itens retornados ou confiança baseada em score nativo |
| W-007 | `_reversa_sdd/memoria_agentica/requirements.md#RF-15` | Gate fail-closed de política de IA integrado a `politica_guardrails.py` | Execução de testes de integração | Memória operacional sem política de IA ativa |
| W-008 | `agente_runtime/grafo/react_loop_helpers.py` | Memória injetada no system prompt apenas quando política de IA ativa | Execução de testes de integração | Memória injetada sem política de IA |
| W-009 | `interface_no_code/views/chat.py` | Correções do usuário armazenadas como `MemoriaNota` tipo=correcao | Execução de testes de integração | Correções não armazenadas na camada 3 |

## Histórico de Re-Extrações

<!-- Esta seção será preenchida pelo agente reverso quando rodar `/reversa` de novo. -->

## Arquivadas

<!-- Esta seção será preenchida quando watch items forem resolvidos ou desativados. -->
