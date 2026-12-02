# skills

> Catalogo reutilizavel de habilidades: compilacao, versionamento, bundles e Skill Creator.

**Conecta com:** agente_runtime (AgentSkill), interface_no_code (wizard, catalogo)

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita skills reutilizáveis, creator, analyzer e bundles.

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
┌─────────────────────────────────────────────────┐
│                  Skill                           │
│     (habilidade reutilizavel no catalogo)       │
├─────────────────────────────────────────────────┤
│  skill_markdown (SKILL.md) · tags · categoria  │
└──────────┬──────────────────────┬───────────────┘
           │                      │
     ┌─────▼─────┐        ┌──────▼──────┐
     │AgentSkill │        │ SkillVersion│
     │(binding)  │        │ (snapshot)  │
     └─────┬─────┘        └─────────────┘
           │
     ┌─────▼──────────┐
     │ AgentTemplate  │
     └────────────────┘
```

---

## Modelos

### Skill

Habilidade reutilizavel no catalogo. Hierarquia: empresa -> departamento -> agente.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `department` | FK -> Department | Departamento (null = escopo empresa) |
| `nome` | CharField | Nome da skill |
| `descricao` | TextField | Descricao |
| `categoria` | Choice | comunicacao / dados / office / gestao / custom |
| `skill_markdown` | TextField | Conteudo SKILL.md completo |
| `tags` | JSONField | Tags para busca |
| `is_system` | BooleanField | Skill do sistema |
| `criado_por` | FK -> Employee | Autor |

### AgentSkill

Pivot entre AgentTemplate e Skill (binding + hierarquia).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `agent_template` | FK -> AgentTemplate | Agente |
| `skill` | FK -> Skill | Skill |
| `ativa` | BooleanField | Ativa para o agente |
| `is_primary` | BooleanField | Skill principal |

### SkillVersion

Snapshot de uma skill a cada compilacao para rollback.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `skill` | FK -> Skill | Skill |
| `version_number` | PositiveInt | Numero da versao |
| `skill_markdown` | TextField | Conteudo SKILL.md |
| `gates_snapshot` | JSONField | Gates na versao |
| `compiled_spec` | JSONField | Spec compilada |

### SkillAuditEvent

Evento de auditoria do ciclo de vida da skill (13 tipos de acao).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `skill_id` | UUIDField | ID da skill |
| `action` | Choice | criar / editar / compilar / etc. |
| `before_snapshot` | JSONField | Estado anterior |
| `after_snapshot` | JSONField | Estado posterior |
| `employee` | FK -> Employee | Responsavel |

### SkillBundle

Arquivo anexado a uma skill (scripts, referencias, templates).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `skill` | FK -> Skill | Skill |
| `caminho` | CharField | Caminho do arquivo |
| `conteudo` | TextField | Conteudo |
| `file_type` | Choice | script / reference / template / config |

### CatalogCategory

Categoria para o catalogo de agentes.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `nome` | CharField | Nome da categoria |
| `slug` | SlugField | Slug unico |
| `icone` | CharField | Icone |

### AgentCatalogEntry

Agente compartilhavel no catalogo com niveis de permissao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `nome` | CharField | Nome no catalogo |
| `descricao` | TextField | Descricao |
| `nivel` | Choice | public / enterprise / department / private |
| `template` | FK -> AgentTemplate | Template base |
| `autor` | FK -> Employee | Autor |
| `downloads` | PositiveInt | Downloads |
| `rating` | DecimalField | Avaliacao |

---

## Compilacao

A compilacao transforma SKILL.md em spec executavel:

```
SKILL.md (markdown)
    │
    ▼
┌──────────────┐
│   Analyzer   │  extrai portas, tools, gates
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Compiled   │  JSON executavel
│   Spec       │
└──────────────┘
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | AgentSkill -> AgentTemplate |
| interface_no_code | Skill list, create, edit, compile |
| mcp_hub | Skill presets |
| plugin | Skills de plugins ativos (escopo "plugin") |

### Integração com Plugins

A função `compilar_skills()` inclui automaticamente SKILL.md de plugins ativos:

```
compilar_skills(agente)
    │
    ├── skills_do_agente()        ← empresa → depto → agente
    │
    └── _skills_de_plugins()      ← plugins ativos do agente
            │
            └── PluginComponent(component_type="skill")
                    │
                    └── SKILL.md content → AgentSpec
```

**Fluxo:**
1. Supervisor ativa plugin para o tenant
2. Agente vincula ao plugin (AgentTemplate.plugins M2M)
3. `compilar_skills()` inclui SKILL.md do plugin
4. Tools do plugin são carregadas por `montar_tools()`

---

## Testes

```powershell
uv run python -m pytest skills/tests/ -v
```
