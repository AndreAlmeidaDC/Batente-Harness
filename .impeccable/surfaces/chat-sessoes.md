# Surface: Chat & Sessões

- **ID:** S4
- **Mode:** Operate
- **Phase:** F4 (pode evoluir incrementalmente; funcionalidade crítica preservada)
- **Status:** redesign visual/UX de fluxo existente

## Purpose
Permitir conversar com colaboradores digitais de forma clara e rápida: iniciar/retomar sessões, enviar mensagens, acompanhar resposta/progresso e acessar fontes/trace sob demanda, com recuperação simples de falhas.

## Scope (rotas / templates / áreas)
- `/chat/`, `/chat/nova/`, `/chat/<uuid:session_id>/` (`chat_agente`, `nova_sessao`).
- Ações: `/chat/<id>/encerrar/`, `/chat/<id>/retry/`, `/chat/<id>/ajax/` (`chat_status_ajax`, polling `live_status/steps`).
- `/sessao/<uuid:session_id>/` (relatório/detalhe).
- `/sequence/` (avaliar integração/remoção conforme `08`).

## Key UX (alinhado a `DESIGN.md` e `03`)
- Seleção/identificação clara de colaborador e contexto; entrada limpa (mensagem/assunto), estados de envio/processando.
- Conversa legível; trace/RAG/fontes/custos em progressive disclosure (sanfona/detalhe), não poluindo o fluxo principal.
- Retomada de histórico, retry visível em falha, encerrar sessão.
- Vínculo com operação/execução quando sessão originada de tarefa (drill-down).

## Backend & data (`04`, `05`, `07`)
- `views/chat.py`, `relatorio_sessao`; execução assíncrona (`transaction.on_commit`), polling JSON existente — manter contratos.
- `live_status`/steps do runtime (grafo/react loop) como fonte de progresso/trace.
- RAG injetado no runtime; exibir fontes quando fornecidas. Bloqueios por política/LLM/permissão comunicados com ação.
- Escopo tenant/sessão obrigatório.

## Accessibility & constraints
- Foco no input, envio por teclado, atualização de status anunciável quando apropriado, contraste em mensagens/estados.
- Sem expor prompts internos/sensíveis indevidamente; respeitar auditoria.

## References
- Mock (padrões de uso), `02` (fluxos chat), `03`, `04` §4, `05` (LLM/RAG), `06` F4, `07`, `08`.
