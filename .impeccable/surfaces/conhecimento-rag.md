# Surface: Conhecimento & RAG

- **ID:** S8
- **Mode:** Operate
- **Phase:** F4
- **Status:** redesign e consolidação de gestão de conhecimento

## Purpose
Permitir enviar, organizar e acompanhar o conhecimento (documentos/base) usado pelos colaboradores, com visibilidade de estado de indexação e configuração de RAG, dentro das permissões e políticas da Empresa.

## Scope (rotas / templates / áreas)
- `/conhecimento/` (lista), `/conhecimento/enviar/`, `/conhecimento/<uuid:documento_id>/` (`views_conhecimento.py`).
- `/config/rag/` (`views_config.configuracoes_rag`).
- APIs de apoio: `/api/listar-conhecimento/`, `/api/upload-conhecimento/`.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Upload simples, lista com status (indexando, pronto, erro), detalhe do documento e ações permitidas.
- Indicadores de prontidão/conhecimento no contexto de ativação/início; feedback acionável em falha de indexação.
- Configuração RAG apresentada com linguagem clara, vinculada a política/modelo de embeddings quando aplicável.

## Backend & data (`04`, `05`, `07`)
- `views_conhecimento.py`, `views_config.py`, app `rag/` (EpochDB, escopo tenant), validações de política/modelo de embeddings.
- Consumo por runtime de chat (injeção de contexto); isolamento por tenant obrigatório.
- Permissões de gestão conforme perfil/escopo.

## Accessibility & constraints
- Upload e tabelas/listas acessíveis; progresso/estado não só por cor.
- Sem expor conteúdo sensível fora do escopo/tenant; erros claros.

## References
- Mock (Ativação etapa Conhecimento, Início atalhos), `02`, `03`, `04` §7, `05` (RAG), `06` F4, `07`, `08`.
