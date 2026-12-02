# Registro de Bugs (Reversa Bugs)

> Gerado pelo Reversa em 2026-10-14. Este arquivo e o contrato do registro de bugs deste projeto.
> Source of truth: cada `<contexto>/bugs/<ID>/bug.md`. Tudo em `generated/` e projecao regeneravel.

## Configuracao do projeto

```yaml
closure_policy: production-service   # local-software | package | production-service
control_mode: gated                  # supervised | gated | autonomous
```

- `closure_policy` define o que "resolvido" exige:
  - `local-software`: testes de regressao passando + veredito de spec
  - `package`: anterior + merge + versao corrigida publicada (+ backports requeridos)
  - `production-service`: anterior + entrega + janela de observacao sem recorrencia
- `control_mode: gated` (padrao): leitura, reproducao isolada e diagnostico fluem sem aprovacao;
  gate obrigatorio para aplicar testes, aplicar change set, alterar spec efetiva, usar harness
  externo com acesso ao projeto e qualquer operacao destrutiva.

## Estrutura

Os bugs sao agrupados por **contexto** (feature, modulo ou caso de uso, na linguagem de quem reporta). Cada contexto e uma pasta agregadora com TUDO daquela area: bugs, inspecoes e views. A pasta nasce sob demanda, quando o primeiro problema da area e reportado; nada e criado vazio.

```text
_reversa_bugs/
├── README.md                    este contrato
├── taxonomy.yaml                vocabulario controlado de area/module/feature
└── <contexto>/                  ex.: pronto-para-publicacao/, sistema-de-credito/
    ├── bugs/BUG-<data>-<sufixo>-<slug>/   pasta unica do bug (endereco IMUTAVEL, nunca se move)
    │   ├── bug.md               registro canonico
    │   ├── evidence/  ├── debate/  └── fix/
    ├── inspections/<varredura>/ relatorios do pente-fino do contexto
    └── generated/               views do contexto, regeneradas pelo /reversa-debugger-graph
```

## Ciclo de vida

`status`: `open` -> `active` -> `resolved`. `phase` detalha a etapa dentro de `active`
(mitigating, reproducing, diagnosing, testing, patching, delivering, observing, awaiting-human).
Bloqueio e condicao (`blocking:`), nunca status. Todo fechamento tem `resolution_kind`.

**Trava de conclusao:** ao satisfazer a closure policy, o bug recebe `DONE.md` na pasta e vira
SOMENTE LEITURA para todos os agentes. Reabertura: remover a trava conscientemente, ou registrar um
bug novo com `regression-of`. A lista dos travados aparece no `graph.html` do contexto (view
derivada, sem edicao manual).

## Regra de rastreabilidade

Todo bug DEVE identificar:

1. A secao de spec que define o comportamento esperado (spec efetiva = original + adendos vigentes).
   Sem spec, o bug carrega o label `spec-gap` e a lacuna e tratada antes da resolucao.
2. O codigo afetado (onde aparece) e, apos investigacao, a causa raiz (onde nasceu), com estado
   epistemologico e evidencias.
3. Os testes de reproducao e de regressao.

Um bug NAO pode ser `resolved: fixed` com `traceability.specs`, `root_cause` (confirmed) ou
`regression_tests` vazios.

## Protocolo dos agentes

1. Registrar (`/reversa-debugger`) NUNCA corrige. Corrigir (`/reversa-debugger-fix`) segue dois gates de
   aprovacao com diff (testes que falham; change set que faz os testes passarem).
2. A spec original NUNCA e editada. Mudanca de spec vira adendo versionado e imutavel em
   `<output_folder>/addenda/bug-<ID>-vNNN.md`, com decisao humana registrada.
3. Diff do codigo e diff/adendo da spec ficam registrados JUNTOS na Resolution do bug.
4. Bugs com `visibility: restricted` ficam fora das views e nada exploravel vai a harness externo.
5. Relacao e causa raiz tem estado epistemologico: hipotese nao e fato.

## Convencoes

- ID canonico: `BUG-<YYYYMMDD>-<sufixo>` (merge-safe). `display_number` e apelido humano.
- Referencias sempre por ID; as views resolvem o caminho.
- Evidencias em `evidence/`, nunca logs gigantes dentro do Markdown.
- Schema completo: ver `bug-schema` na documentacao do Reversa (agents/reversa-debugger/references/).
