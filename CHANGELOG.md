# Changelog

Todas as mudanças relevantes deste projeto devem ser registradas aqui.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota versionamento semântico quando aplicável.

## [Unreleased]

### Added
- Documentação de piloto público: `SECURITY.md`, `CONTRIBUTING.md`, templates de issue/PR.
- README principal atualizado para release/piloto (arquitetura, módulos, setup, governança, avisos).
- EpochDB atualizado de `1.11.2` para `1.14.2` com novas funcionalidades de memória:
  - Wildcard `*` / `all` para consulta agregada em todos os namespaces de um tenant
  - Namespaces aninhados (`tenant/departamento/setor`) com scoped API keys para isolamento RBAC granular
  - Adaptive Query (`/adaptive_query`) com roteamento automático de estratégia de busca (vetorial, grafo, BM25, híbrido)
  - Precisão-first retrieval com `MAX_QUERY_K=50`, decomposição de query e cold-tier BM25
  - Novos parâmetros de query: `expand_hops`, `cold_search_mode`, `context_window`
  - Model pooling para eliminação de carregamento duplicado de embedder/extractor (~600MB por tenant)

### Changed
- `scripts/setup_leigo.sh`: aviso final de produção corrigido para exigir `SANDBOX_PROVIDER` efêmero seguro (não vazio/docker).
- `docs/setup-leigo/*`: ajustes de consistência para modo full Docker, portas/rede interna e fluxo de migração.
- `docs/rag/README.md`: versão atualizada para 1.2 com documentação de wildcard, namespaces aninhados, Adaptive Query e novos parâmetros de query.
- `memoria_agentica/README.md`: adaptador atualizado para EpochDB 1.14.2; menção a `MAX_QUERY_K=50` e novos parâmetros de query.
- `README.md`: stack técnica atualizada para EpochDB 1.14.2; nova seção "Novidades da Memória (EpochDB 1.14.2)".

### Fixed
- Correções de renderização do chat: normalização defensiva de conteúdo `[object Object]` (backend + template/marked).

## [0.2.15] - 2026-11-26

### Added
- Governança de IA, portal LGPD/compresa, observabilidade e hardening de produção (features 008/009 e trabalhos correlatos).
- EpochDB como banco único do RAG (feature 009).

### Notes
- Release em fase de piloto. Antes de uso público, validar smoke de release, backup/restore e configuração segura de produção.