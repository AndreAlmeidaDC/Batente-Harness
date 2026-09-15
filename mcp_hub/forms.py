"""Forms do MCP Hub."""

from django import forms

from mcp_hub.models import McpPreset, McpServerConnector


class McpForm(forms.ModelForm):
    """Form para criar/editar um servidor MCP."""

    api_key = forms.CharField(
        label="Chave de API / Token",
        required=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Cole sua chave ou token aqui",
            "autocomplete": "new-password",
        }),
        help_text="Chave de autenticacao para o servidor MCP. Armazenada de forma segura no Vault.",
    )
    custom_headers = forms.CharField(
        label="Headers HTTP customizados",
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 3,
            "placeholder": '{"x-client-id": "SUA_KEY", "x-client-secret": "SEU_SECRET", "x-odata-env": "prod"}',
        }),
        help_text=(
            "Headers HTTP enviados em cada requisicao (formato JSON). "
            "Use para autenticacao via headers customizados (ex: Mercado Eletronico). "
            "Chaves sensiveis ficam salvas em texto puro — use apenas em ambientes seguros."
        ),
    )

    class Meta:
        model = McpServerConnector
        fields = ["name", "transport_type", "command", "args", "endpoint_url"]
        widgets = {
            "args": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.api_key_vault_ref:
            self.fields["api_key"].widget.attrs["placeholder"] = "Chave ja configurada. Deixe vazio para manter."
            self.fields["api_key"].help_text = (
                "Deixe vazio para manter a chave atual. "
                "Preencha apenas se quiser trocar."
            )
        # Carrega custom_headers do user_config
        if self.instance and self.instance.pk:
            custom = self.instance.user_config.get("custom_headers", {})
            if custom:
                import json
                self.fields["custom_headers"].initial = json.dumps(custom, indent=2)

    def clean_custom_headers(self):
        """Valida e converte custom_headers JSON."""
        import json
        raw = self.cleaned_data.get("custom_headers", "").strip()
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise forms.ValidationError("O formato deve ser um objeto JSON (chave: valor).")
            return parsed
        except json.JSONDecodeError as exc:
            raise forms.ValidationError(f"JSON invalido: {exc}") from exc


class McpAtivarForm(forms.Form):
    """Form dinamico de ativacao de preset.

    Os campos sao renderizados em tempo de execucao baseado em config_fields do preset.
    """

    def __init__(self, config_fields=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.config_fields = config_fields or []

        for campo in self.config_fields:
            field_name = campo["name"]
            field_type = campo.get("type", "text")
            required = campo.get("required", True)
            placeholder = campo.get("placeholder", "")
            help_text = campo.get("help_text", "")

            if field_type == "password":
                self.fields[field_name] = forms.CharField(
                    label=campo["label"],
                    required=required,
                    widget=forms.PasswordInput(attrs={"placeholder": placeholder}),
                    help_text=help_text,
                )
            elif field_type == "url":
                self.fields[field_name] = forms.URLField(
                    label=campo["label"],
                    required=required,
                    widget=forms.TextInput(attrs={"placeholder": placeholder, "type": "url"}),
                    help_text=help_text,
                )
            else:
                self.fields[field_name] = forms.CharField(
                    label=campo["label"],
                    required=required,
                    widget=forms.TextInput(attrs={"placeholder": placeholder}),
                    help_text=help_text,
                )
