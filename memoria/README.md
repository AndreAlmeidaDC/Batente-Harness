# memoria

> Memória episodica do funcionário e RAG lexical escopado por departamento. Isolamento rígido por tenant.

**Conecta com:** agente_runtime (sessions), multi_tenant (Employee, Department)

**Segurança e governança (LGPD):**
- EpisodicMemory isolado por employee → tenant
- SemanticDocument isolado por department → tenant
- Dados de memória seguem retenção do tenant (90/180 dias)
- Anonimização de dados pessoais na memória

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita a memória de sessão/agente.

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Visao Geral

```
┌─────────────────────────────────────────────────────┐
│                   Memoria                            │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────────────┐  ┌──────────────────────────┐ │
│  │  EpisodicMemory  │  │  SemanticDocument         │ │
│  │  (perfil do      │  │  (conhecimento indexado)  │ │
│  │   funcionario)   │  │                           │ │
│  └──────────────────┘  └──────────────────────────┘ │
│                                                      │
└─────────────────────────────────────────────────────┘
```

---

## Modelos

### EpisodicMemory

Memoria de curto prazo do funcionario (perfil, preferencias).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `employee` | FK -> Employee | Funcionario |
| `key` | CharField | Chave (ex: "preferencia_idioma") |
| `value` | JSONField | Valor (ex: "portugues") |

### SemanticDocument

Documento de conhecimento indexado para RAG.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `department` | FK -> Department | Departamento |
| `document_name` | CharField | Nome do documento |
| `status` | CharField | Status da indexacao |

### SemanticDocumentChunk

Chunk do documento com embedding para busca.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `document` | FK -> SemanticDocument | Documento pai |
| `department` | FK -> Department | Departamento |
| `content` | TextField | Conteudo do chunk |
| `vector_embedding` | JSONField | Vetor de embedding |
| `source_reference` | CharField | Referencia da fonte |

### RagQueryLog

Log de queries RAG para observabilidade.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `query` | TextField | Query executada |
| `results_count` | PositiveInt | Resultados encontrados |
| `duration_ms` | PositiveInt | Duracao |

---

## Diferenca entre rag/ e memoria/

| Aspecto | rag/ | memoria/ |
|---------|------|----------|
| **Motor vetorial** | EpochDB (serviço `epochdb`) | Embeddings em DB |
| **Motor de grafo** | EpochDB (triplas) | Nao |
| **Escopo** | empresa/departamento/agente | departamento |
| **Complexidade** | Pipeline hibrido completo | Simples |
| **Uso** | RAG corporativo | Conhecimento do departamento |

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session -> RagQueryLog |
| multi_tenant | Employee -> EpisodicMemory, Department -> SemanticDocument |
| contexto | Pipeline de contexto |

---

## Testes

```powershell
uv run python -m pytest memoria/tests/ -v
```
