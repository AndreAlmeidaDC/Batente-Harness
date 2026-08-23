"""Forms do A2A Hub."""

import json

from django import forms

from a2a_hub.models import A2aAgentCard, A2aConnector


class A2aAgentCardForm(forms.ModelForm):
    """Form para criar/editar Agent Card."""

    api_key = forms.CharField(
        label="Chave de API",
        widget=forms.PasswordInput(
            attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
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
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                    "placeholder": "Ex: Agente de Credito",
                }
            ),
            "descricao": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                    "placeholder": "O que este agente faz",
                }
            ),
            "card_url": forms.URLInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm font-mono focus:outline-none focus:border-primary",
                    "placeholder": "https://agente.example.com/.well-known/agent-card.json",
                }
            ),
            "card_type": forms.Select(
                attrs={
                    "class": "w-full px-3 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                }
            ),
            "endpoint_url": forms.URLInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm font-mono focus:outline-none focus:border-primary",
                    "placeholder": "https://agente.example.com/a2a",
                }
            ),
            "auth_type": forms.Select(
                attrs={
                    "class": "w-full px-3 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                }
            ),
            "auth_config": forms.Textarea(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm font-mono focus:outline-none focus:border-primary",
                    "rows": 2,
                    "placeholder": '{"header": "X-API-Key", "prefix": ""}',
                }
            ),
            "skills_json": forms.Textarea(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm font-mono focus:outline-none focus:border-primary",
                    "rows": 4,
                    "placeholder": '[{"id": "skill-id", "name": "Nome", "description": "...", "tags": ["tag"]}]',
                }
            ),
            "provider_org": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                    "placeholder": "Nome da organizacao",
                }
            ),
            "provider_url": forms.URLInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                    "placeholder": "https://example.com",
                }
            ),
            "version": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2.5 rounded-lg border border-border-muted bg-surface text-on-surface text-sm focus:outline-none focus:border-primary",
                    "placeholder": "1.0",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            if self.instance.auth_config:
                self.fields["auth_config"].initial = json.dumps(
                    self.instance.auth_config, indent=2
                )
            if self.instance.skills_json:
                self.fields["skills_json"].initial = json.dumps(
                    self.instance.skills_json, indent=2
                )
