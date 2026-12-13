# Gestão de Branches e Fluxo de Projeto

> Status: ativo para o piloto. Define como organizar `main` e as branches de trabalho.
> Processo de correção (6 portões, severidade, contribuição externa): `docs/processo-correcoes.md`.

## Objetivo

- Manter `main` sempre estável e pronta para piloto/release.
- Isolar trabalho em branches curtas, revisáveis e com CI verde.

## Modelo: trunk-based

A `main` é o único tronco. Toda branch nasce dela e volta para ela por PR pequeno
e de vida curta. Não existe branch de integração intermediária.

Motivo da mudança: a `dev` chegou a **89 commits de atraso** em relação à `main` e
passou a acumular trabalho que já estava no tronco. Promover `dev -> main` exigiria
rebase amplo e revalidação total, com risco desproporcional ao ganho.

## Níveis de branch

| Nível | Padrão | Base | PR destino | Quando usar | Regra |
|---|---|---|---|---|---|
| Estável | `main` | — | — | Release/piloto/produção | Protegida. Sem push direto. Só merge por PR com gates verdes e revisão. |
| Feature | `feat/<escopo>` | `main` | `main` | Nova capacidade ou evolução | Escopo pequeno, um objetivo, testes do escopo. |
| Correção | `fix/<escopo>` | `main` | `main` | Bug não urgente (SEV2/SEV3) | Prova vermelho→verde obrigatória. |
| Hotfix | `hotfix/<escopo>` | `main` | `main` | Incidente de produção/piloto ou segurança (SEV1) | Corrigir mínimo necessário; sem backport (não há mais `dev` ativo). |
| Release (opcional) | `release/<versao>` | `main` | `main` | Congelar para smoke, docs e tag | Usar quando houver janela de estabilização. |
| Docs/Chore | `docs/<escopo>`, `chore/<escopo>` | `main` | `main` | Documentação ou manutenção | PR pequeno, gates do escopo. |
| **Legado** | `dev` | — | — | Arquivada | Não recebe trabalho novo nem correções; serve só de histórico. |

## Fluxo padrão

```text
feat/*  fix/*  hotfix/*  docs/*
   \      |       |       /
    \     |       |      /
              main  ──▶  tag vX.Y.Z
```

## Estado real da proteção (2026-12-13)

Proteção ativa na `main` (verificada pela API):

| Regra | Estado verificado |
|---|---|
| PR obrigatório na `main` | ✅ ativo (push direto recusado) |
| Checks obrigatórios (`Ruff lint + format`, `Deploy (compose e imagem)`, `Testes pytest`) | ✅ exigidos |
| Force-push e deleção da branch | ✅ bloqueados |
| Resolução de conversas antes do merge | ✅ exigida |
| Regras aplicadas também a admins | ✅ (`enforce_admins`) |
| Aprovação mínima | 0 (mantenedor único; autoaprovação não é possível) |
| Branch atualizada antes do merge | não exigida (`strict: false`) — o squash merge parte da `main` |

Enquanto o projeto tiver um único mantenedor, a qualidade é garantida pelos três checks
obrigatórios e pela revisão de processo (issue → vermelho → PR → verde), não pela contagem
de aprovações. Com um segundo mantenedor, elevar `required_approving_review_count` para 1.

## Regras de proteção (GitHub)

### `main`
- Exigir Pull Request antes de merge.
- Exigir status checks verdes com os nomes reais dos jobs: `Ruff lint + format`,
  `Deploy (compose e imagem)`, `Testes pytest`.
- Exigir aprovação de outra pessoa (0 enquanto houver um único mantenedor).
- Bloquear push direto e force-push.
- Exigir branch atualizada antes do merge.

### `dev` (legado)
- Não recebe PR. Branch mantida apenas como histórico; qualquer conteúdo inédito
  deve ser extraído em `fix/*`/`feat/*` a partir da `main`.

## Definição de pronto

### PR para `main`
- [ ] Issue de origem com reprodução e critério de aceite.
- [ ] Prova vermelho→verde anexada (falha antes, passa depois).
- [ ] Escopo focado, com a lista de arquivos esperados declarada.
- [ ] `ruff check .` e `ruff format --check` OK.
- [ ] `pytest` do escopo **e do módulo vizinho** OK.
- [ ] `makemigrations --check` OK quando houver mudança de modelo.
- [ ] `docker compose config` OK quando houver mudança de deploy/compose.
- [ ] `./scripts/smoke_release.sh` OK em ambiente Docker limpo, antes de piloto público.
- [ ] `CHANGELOG.md` e versão atualizados quando a release muda.
- [ ] Docs de operação/setup atualizadas se o fluxo mudou.
- [ ] Sem segredos, sem dados pessoais em logs/prints.
- [ ] Backup/restore drill validado antes de piloto público aberto.

## Situação atual e migração recomendada

Estado observado em 2026-12-13:

- Release **1.2.0** publicada (tag + GitHub Release), consolidando segurança e processo.
- `main` **protegida**: 3 checks obrigatórios, force-push/deleção bloqueados.
- PRs #25–#29 validadas e sendo incorporadas uma por patch (`1.2.1`, `1.2.2`, …).
- `uv.lock` dessincronizado na `main` antiga foi resolvido (PR #15 fechado como obsoleto).
- `dev` **89 commits atrás** da `main`; não é mais base de nada.

### Passos seguros

1. **Enviar o commit local em branch + PR** (nunca push direto): `fix/v1.2.0-issues-7-10-11-12`.
2. ~~**Ativar a proteção da `main`** com os três checks reais.~~ Feito em 2026-12-13.
3. **Aprovar os runs** das PRs de fork antes de avaliar; sem isso não há gate.
4. **Mergear as PRs validadas** em squash, uma por vez, rodando o teste pós-merge.
5. **Encerrar o legado:** fechar `#15`, `#16` e a issue `#14` como obsoletas; extrair
   apenas os deltas reais de `#2`, `#3`, `#4` e `#6`.

## Convenções de nomenclatura

- Branch: `feat/chat-etapa-dinamica`, `fix/relatorio-passos-fallback`, `hotfix/1.2.1-envelope-anexo`.
- Commit: `feat: ...`, `fix: ...`, `docs: ...`, `chore: ...`, `refactor: ...`, `test: ...`.
- Tag: `vX.Y.Z` na `main`, após merge de release.

## O que não fazer

- Não fazer push direto em `main`.
- Não misturar docs de piloto com refatorações grandes no mesmo PR.
- Não commitar `.env`, `.vault/`, `data/`, dumps, chaves ou logs.
- Não usar `--force` em branches compartilhadas sem alinhamento.