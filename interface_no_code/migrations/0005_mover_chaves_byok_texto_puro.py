# TRACE: 008-alta-coesao-baixo-acoplamento | item 2 move chaves BYOK texto puro p/ vault | sha256:9c75b9a1
"""Move chaves BYOK gravadas em texto puro para o Vault (item 2 da auditoria 2.0).

A view `configuracoes_byok` antiga copiava o valor digitado direto para
`byok_api_key_vault_ref`/`platform_api_key_vault_ref`. Este passe varre as
configurações, reconhece valores fora do formato ``tenant:provedor:id`` e os
substitui pela referência devolvida pelo adaptador de Vault.

Falha do Vault nunca derruba o ``migrate``: o valor problemático fica no
lugar (com erro no log) para correção manual — preferível a bloquear deploy.
"""

from __future__ import annotations

import logging
import re

from django.db import migrations

logger = logging.getLogger(__name__)

#: Formato canônico de vault_ref: ``tenant:provedor:id``.
REF_RE = re.compile(r"^\d+:[^:]+:[^:]+$")

#: (nome do campo, provedor usado na ref) — mesmo par do ByokForm.
CAMPOS: tuple[tuple[str, str], ...] = (
    ("byok_api_key_vault_ref", "byok"),
    ("platform_api_key_vault_ref", "platform"),
)


def _mover_chaves_texto_puro(apps, schema_editor) -> None:
    """Substitui chaves em texto puro pela vault_ref correspondente."""
    del schema_editor
    TenantByokConfig = apps.get_model("billing_byok", "TenantByokConfig")
    from billing_byok.services.vault import VaultIndisponivel, obter_adaptador_vault

    vault = None
    total = 0
    for cfg in TenantByokConfig.objects.all().iterator():
        for campo, provedor in CAMPOS:
            valor = getattr(cfg, campo) or ""
            if not valor or REF_RE.match(valor):
                continue
            try:
                if vault is None:
                    vault = obter_adaptador_vault()
                setattr(cfg, campo, vault.set_secret(str(cfg.tenant_id), provedor, valor))
                cfg.save(update_fields=[campo])
                total += 1
            except (VaultIndisponivel, OSError, ValueError) as exc:
                logger.error(
                    "migracao item2: nao foi mover chave de %s (%s): %s",
                    cfg.pk,
                    campo,
                    exc,
                )
    logger.info("migracao item2: %s chave(s) movida(s) para o vault", total)


class Migration(migrations.Migration):
    dependencies = [
        ("billing_byok", "0005_add_model_pricing"),
        ("interface_no_code", "0004_remove_skill_criado_por_remove_skill_department_and_more"),
    ]

    operations = [
        migrations.RunPython(_mover_chaves_texto_puro, migrations.RunPython.noop),
    ]
