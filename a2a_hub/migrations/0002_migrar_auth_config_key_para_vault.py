"""T137 — move `auth_config['key']` plaintext do A2aAgentCard para o Vault.

Para cada card com segredo em texto plano, guarda o valor no Vault (mesmo
serviço usado pela view) e substitui por `auth_config['vault_ref']`. A
migração é transacional no banco; a escrita no Vault é arquivo e, se
falhar, a migração aborta (segredo plaintext não sobrevive à ação).

Reversão best-effort: restaura `key` a partir do Vault quando a ref ainda
resolve; ref indisponível é registrada em log e pulada.
"""

from __future__ import annotations

import logging

from django.db import migrations

logger = logging.getLogger(__name__)


def _migrar_para_vault(apps, schema_editor):
    """Encaminha segredos em texto plano para o Vault e remove o campo `key`."""
    A2aAgentCard = apps.get_model("a2a_hub", "A2aAgentCard")
    from mcp_hub.services.credentials import credential_service

    db_alias = schema_editor.connection.alias
    for card in A2aAgentCard.objects.using(db_alias).exclude(auth_config={}).iterator():
        cfg = dict(card.auth_config or {})
        segredo = cfg.pop("key", None)
        if not segredo:
            continue
        ref = credential_service.salvar_credencial(
            tenant_id=str(card.tenant_id),
            preset_nome=f"a2a_{card.pk}",
            campo_nome="key",
            valor=segredo,
        )
        cfg["vault_ref"] = ref
        card.auth_config = cfg
        card.save(using=db_alias, update_fields=["auth_config"])


def _restaurar_plaintext(apps, schema_editor):
    """Reversão best-effort: devolve o segredo do Vault para `auth_config['key']`."""
    A2aAgentCard = apps.get_model("a2a_hub", "A2aAgentCard")
    from billing_byok.services.vault import VaultRefInvalida
    from mcp_hub.services.credentials import credential_service

    db_alias = schema_editor.connection.alias
    for card in A2aAgentCard.objects.using(db_alias).exclude(auth_config={}).iterator():
        cfg = dict(card.auth_config or {})
        ref = cfg.get("vault_ref")
        if not ref or cfg.get("key"):
            continue
        try:
            segredo = credential_service.obter_credencial(ref)
        except (VaultRefInvalida, OSError):
            logger.warning("T137 (reversao): ref indisponivel | card=%s", card.pk)
            continue
        cfg["key"] = segredo
        card.auth_config = cfg
        card.save(using=db_alias, update_fields=["auth_config"])


class Migration(migrations.Migration):
    """Move segredos A2A de `auth_config['key']` para o Vault."""

    dependencies = [
        ("a2a_hub", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(_migrar_para_vault, _restaurar_plaintext),
    ]
