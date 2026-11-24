# TRACE: 008-alta-coesao-baixo-acoplamento | Forms do A2A Hub. | sha256:4d92dcb6
"""Forms do A2A Hub."""

import json

from django import forms

from a2a_hub.models import A2aAgentCard


class A2aAgentCardForm(forms.ModelForm):
    """Form para criar/editar Agent Card."""

    api_key = forms.CharField(
        label="Chave de API",
        widget=forms.PasswordInput(
            attrs={
                "class": (
                    "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                    "bg-surface text-on-surface text-sm focus:outline-none "
                    "focus:border-primary"
                ),
                "placeholder": "Chave de API do agente (opcional)",
                "autocomplete": "new-password",
            }
        ),
        required=False,
        help_text="Deixe vazio para manter a chave atual ao editar.",
    )

    class Meta:
        model = A2aAgentCard
        fields = [
            "nome",
            "descricao",
            "card_url",
            "card_type",
            "endpoint_url",
            "auth_type",
            "auth_config",
            "skills_json",
            "provider_org",
            "provider_url",
            "version",
        ]
        widgets = {
            "nome": forms.TextInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                    "placeholder": "Ex: Agente de Credito",
                }
            ),
            "descricao": forms.TextInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                    "placeholder": "O que este agente faz",
                }
            ),
            "card_url": forms.URLInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm font-mono "
                        "focus:outline-none focus:border-primary"
                    ),
                    "placeholder": "https://agente.example.com/.well-known/agent-card.json",
                }
            ),
            "card_type": forms.Select(
                attrs={
                    "class": (
                        "w-full px-3 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                }
            ),
            "endpoint_url": forms.URLInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm font-mono "
                        "focus:outline-none focus:border-primary"
                    ),
                    "placeholder": "https://agente.example.com/a2a",
                }
            ),
            "auth_type": forms.Select(
                attrs={
                    "class": (
                        "w-full px-3 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                }
            ),
            "auth_config": forms.Textarea(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm font-mono "
                        "focus:outline-none focus:border-primary"
                    ),
                    "rows": 2,
                    "placeholder": '{"header": "X-API-Key", "prefix": ""}',
                }
            ),
            "skills_json": forms.Textarea(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm font-mono "
                        "focus:outline-none focus:border-primary"
                    ),
                    "rows": 4,
                    "placeholder": '[{"id": "skill-id", "name": "Nome", "description": "...", "tags": ["tag"]}]',
                }
            ),
            "provider_org": forms.TextInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                    "placeholder": "Nome da organizacao",
                }
            ),
            "provider_url": forms.URLInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                    "placeholder": "https://example.com",
                }
            ),
            "version": forms.TextInput(
                attrs={
                    "class": (
                        "w-full px-4 py-2.5 rounded-lg border border-border-muted "
                        "bg-surface text-on-surface text-sm focus:outline-none "
                        "focus:border-primary"
                    ),
                    "placeholder": "1.0",
                }
            ),
        }

    def clean_auth_config(self):
        """Rejeita segredo em texto plano no JSON de auth (T137).

        O segredo só entra pelo campo dedicado `api_key`, que vai ao Vault;
        `auth_config` aceita apenas metadados (`header`, `prefix`, `vault_ref`).

        Returns:
            Dict validado de config de auth.

        Raises:
            ValidationError: se o JSON contiver o campo `key`.
        """
        valor = self.cleaned_data.get("auth_config") or {}
        if isinstance(valor, dict) and "key" in valor:
            raise forms.ValidationError(
                "Chave em texto plano não é permitida em auth_config. "
                "Use o campo 'Chave de API' (guardada no Vault)."
            )
        return valor

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            if self.instance.auth_config:
                self.fields["auth_config"].initial = json.dumps(self.instance.auth_config, indent=2)
            if self.instance.skills_json:
                self.fields["skills_json"].initial = json.dumps(self.instance.skills_json, indent=2)
