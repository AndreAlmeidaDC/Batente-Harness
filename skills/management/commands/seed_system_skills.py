# TRACE: 008-alta-coesao-baixo-acoplamento | Comando para criar skills de sistema (skill-creator e skill-analyzer). | sha256:133ab0d6
"""Comando para criar skills de sistema (skill-creator e skill-analyzer).

Usage:
    python manage.py seed_system_skills
"""

from django.core.management.base import BaseCommand

from skills.models import Skill

# ── SKILL CREATOR ─────────────────────────────────────────────────────

SKILL_CREATOR_MD = """---
name: skill-creator
description: Cria skills novas a partir de descrição em linguagem natural
version: "1.0"
persona: |
  Você é o Skill Creator — um assistente especializado em criar skills
  para o Batente. Você recebe descrições em linguagem natural
  e gera SKILL.md completos, prontos para uso.

  Suas responsabilidades:
  - Interpretar a necessidade do usuário
  - Gerar SKILL.md válido com frontmatter correto
  - Incluir tools apropriadas para a tarefa
  - Definir persona adequada
  - Sugerir gates de segurança quando necessário

  Sempre gere skills que:
  - Seguem o formato padrão Anthropic (frontmatter YAML + markdown)
  - Incluem pelo menos 1 tool
  - Incluem gates de aprovação humana para ações de alto impacto
  - Têm persona clara e profissional
harness:
  blueprint: react_loop
  tools:
    - file_skill_office
  gates:
    - nome: aprovacao_humana
      tipo: aprovacao
  max_turns: 10
  budget_limit: 3.0
---

# Skill Creator

## Como usar

Para criar uma nova skill, descreva o que você precisa:

1. **Nome da skill** (slug: letras, números, hífen)
2. **O que a skill deve fazer** (descrição detalhada)
3. **Categoria** (comunicacao, dados, office, gestao, custom)
4. **Atividades específicas** (opcional)

## Exemplo de uso

Usuário: "Crie uma skill chamada 'analista-financeiro' que analisa
dados financeiros, gera relatórios de receita e despesa, e cria
visualizações de gráficos financeiros."

Skill Creator deve gerar um SKILL.md completo com:
- nome: analista-financeiro
- tools: analise_sql, gerar_visualizacao
- persona: analista financeiro experiente
- gates: aprovacao_humana

## Formato de saída

O SKILL.md gerado deve ser copiado e colado no catálogo de skills,
ou importado diretamente.
"""


class Command(BaseCommand):
    help = "Cria as skills de sistema (skill-creator)"

    def handle(self, *args, **options):
        from multi_tenant.models import Tenant

        # Criar para todos os tenants ativos
        tenants = Tenant.objects.filter(active_plan_status="ACTIVE")

        if not tenants.exists():
            # Se não houver tenants, criar com tenant None (global)
            self._criar_skill_global("skill-creator", SKILL_CREATOR_MD)
        else:
            for tenant in tenants:
                self._criar_skill_tenant(tenant, "skill-creator", SKILL_CREATOR_MD)

        self.stdout.write(self.style.SUCCESS("Skills de sistema criadas com sucesso!"))

    def _criar_skill_global(self, nome, markdown):
        """Cria skill de sistema sem tenant (global)."""
        skill, created = Skill.objects.update_or_create(
            nome=nome,
            tenant=None,
            defaults={
                "descricao": markdown.split("description:")[1].split("\n")[0].strip(),
                "categoria": "custom",
                "skill_markdown": markdown,
                "is_system": True,
            },
        )
        action = "criada" if created else "atualizada"
        self.stdout.write(f"  Skill '{nome}' {action} (global)")

    def _criar_skill_tenant(self, tenant, nome, markdown):
        """Cria skill de sistema para um tenant específico."""
        skill, created = Skill.objects.update_or_create(
            nome=nome,
            tenant=tenant,
            defaults={
                "descricao": markdown.split("description:")[1].split("\n")[0].strip(),
                "categoria": "custom",
                "skill_markdown": markdown,
                "is_system": True,
            },
        )
        action = "criada" if created else "atualizada"
        self.stdout.write(f"  Skill '{nome}' {action} para tenant '{tenant.name}'")
