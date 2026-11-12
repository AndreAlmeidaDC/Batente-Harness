# TRACE: 008-alta-coesao-baixo-acoplamento | Forms do MCP Hub. | sha256:67b00cc6
"""Forms do MCP Hub.

Segurança (item 18 da auditoria 2.0): servidores STDIO rodam como processo
filho do servidor da plataforma, então o ``McpForm`` é **preset-only** —
comando e argumentos vêm exclusivamente de um ``McpPreset`` aprovado; a
interface nunca aceita comando livre.
"""

from django import forms

from mcp_hub.models import McpPreset, McpServerConnector
from permissoes.mcp_stdio import ComandoMcpBloqueado, validar_comando_stdio


def _args_livres_do_post(data) -> list:
    """Extrai ``args`` do POST para a checagem de auditoria (best-effort).

    O campo não é mais um field do form; o valor vem cru do request (string
    JSON no formato antigo ou lista). Falha de parsing vira lista vazia — a
    decisão de recusa é do comando, não do formato dos args.
    """
    import json

    brutos = data.get("args") or []
    if isinstance(brutos, list):
        return brutos
    if isinstance(brutos, str):
        try:
            return json.loads(brutos) if brutos.strip() else []
        except (json.JSONDecodeError, ValueError):
            return []
    return []


class McpForm(forms.ModelForm):
    """Form para criar/editar um servidor MCP (STDIO só via preset aprovado)."""

    api_key = forms.CharField(
        label="Chave de API / Token",
        required=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Cole sua chave ou token aqui",
                "autocomplete": "new-password",
            }
        ),
        help_text="Chave de autenticacao para o servidor MCP. Armazenada de forma segura no Vault.",
    )
    custom_headers = forms.CharField(
        label="Headers HTTP customizados",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": '{"x-client-id": "SUA_KEY", "x-client-secret": "SEU_SECRET", "x-odata-env": "prod"}',
            }
        ),
        help_text=(
            "Headers HTTP enviados em cada requisicao (formato JSON). "
            "Use para autenticacao via headers customizados (ex: Mercado Eletronico). "
            "Chaves sensiveis ficam salvas em texto puro — use apenas em ambientes seguros."
        ),
    )
    preset_stdio = forms.ModelChoiceField(
        label="Preset aprovado (STDIO)",
        queryset=McpPreset.objects.filter(transport_type="STDIO", is_active=True).order_by("nome"),
        required=False,
        empty_label="— Selecione um preset —",
        help_text=(
            "Servidores STDIO rodam no servidor da plataforma: o comando e os "
            "argumentos vêm apenas de presets aprovados pela plataforma "
            "(comando livre não é aceito)."
        ),
    )
    # Campo oculto só para acolher POSTs legados/scripts e expor o erro em
    # ``form.errors["command"]`` — a UI nunca o preenche e o valor bruto é
    # recusado/auditado no clean(); o comando efetivo vem do preset.
    command = forms.CharField(
        label="Comando",
        required=False,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = McpServerConnector
        fields = ["name", "transport_type", "endpoint_url"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.api_key_vault_ref:
            self.fields["api_key"].widget.attrs["placeholder"] = (
                "Chave ja configurada. Deixe vazio para manter."
            )
            self.fields[
                "api_key"
            ].help_text = "Deixe vazio para manter a chave atual. Preencha apenas se quiser trocar."
        # Carrega custom_headers do user_config
        if self.instance and self.instance.pk:
            custom = self.instance.user_config.get("custom_headers", {})
            if custom:
                import json

                self.fields["custom_headers"].initial = json.dumps(custom, indent=2)
        # Pre-seleciona o preset de origem na edição de um conector STDIO
        if (
            self.instance
            and self.instance.pk
            and self.instance.preset_origin_id
            and self.instance.transport_type == "STDIO"
        ):
            self.initial.setdefault("preset_stdio", self.instance.preset_origin_id)

    def clean(self):
        """STDIO preset-only (fail-closed): comando livre é sempre recusado.

        Comando livre recebido passa primeiro pela allowlist
        ``validar_comando_stdio`` (mesma regra do spawn, auditada em
        ``SecurityEvent``) e depois pela política preset-only; o comando/args
        efetivos vêm sempre do preset aprovado escolhido.
        """
        cleaned_data = super().clean()
        transporte = cleaned_data.get("transport_type")
        comando_livre = str(self.data.get("command") or "").strip()

        if transporte != "STDIO":
            cleaned_data["command"] = ""
            cleaned_data["args"] = []
            return cleaned_data

        preset = cleaned_data.get("preset_stdio")
        if comando_livre:
            try:
                validar_comando_stdio(comando_livre, _args_livres_do_post(self.data))
            except ComandoMcpBloqueado as exc:
                raise forms.ValidationError({"command": str(exc)}) from exc
            if preset is None:
                raise forms.ValidationError(
                    {"command": "Comando livre nao e aceito; selecione um preset aprovado."}
                )
            if comando_livre != preset.command.strip():
                raise forms.ValidationError(
                    {"command": "Comando livre nao e aceito; o comando vem do preset escolhido."}
                )
        elif preset is None:
            raise forms.ValidationError(
                {"preset_stdio": "STDIO exige um preset aprovado pela plataforma."}
            )

        comando = preset.command.strip()
        args = list(preset.args or [])
        try:
            validar_comando_stdio(comando, args)
        except ComandoMcpBloqueado as exc:
            raise forms.ValidationError({"preset_stdio": str(exc)}) from exc
        cleaned_data["command"] = comando
        cleaned_data["args"] = args
        return cleaned_data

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
