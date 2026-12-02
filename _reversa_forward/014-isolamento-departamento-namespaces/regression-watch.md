# Regression Watch — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 014-isolamento-departamento-namespaces
**Data:** 2026-12-01
**Âncora:** `_reversa_sdd/` (legado: `architecture.md` + `domain.md`)

---

## 1. Watch principal (regras modificadas na feature)

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W015 | `rag/services/servidor_multitenant.py`, `RegistroEpochDB.obter()` | Chave do registry é `(tenant_id, namespace)` | presença | `obter()` usa apenas `tenant_id` como chave |
| W016 | `rag/services/servidor_multitenant.py`, `criar_instancia_epochdb()` | `namespace` passado para o construtor `EpochDB` | presença | `EpochDB()` chamado sem parâmetro `namespace` |
| W017 | `rag/services/servidor_multitenant.py`, `_criar()` | Namespace repassado para a fábrica de instância | presença | `_criar()` não passa `namespace` para `_fabrica_instancia` |

---

## 2. Histórico de re-extrações

*Inicialmente vazio. Será preenchido pelo agente reverso quando rodar `/reversa` de novo.*

---

## 3. Arquivadas

*Inicialmente vazio.*

---

## Observações (regras 🟡/🔴, sem peso de regressão)

- O callback `verificar_contexto_pleno` (herdado da feature 013) serve como scoped API key para departamentos; a implementação concreta do callback fica a cargo da camada de aplicação
- T050–T056 bloqueadas por falta de `uv sync` e Docker; validação completa de testes e smoke release pendente
- A Política de IA do tenant não foi alterada; namespaces aninhados são decisão técnica de memória

---

Gerado por /reversa-coding em 2026-12-01