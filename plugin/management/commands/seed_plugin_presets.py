"""Seed command para presets de plugins nativos."""

from django.core.management.base import BaseCommand

from plugin.models import PluginPreset


PRESETS = [
    {
        "nome": "Data Scientist",
        "slug": "data-scientist",
        "descricao": "Análise avançada de dados com DuckDB, pipeline de tratamento e sandbox de código.",
        "descricao_longa": (
            "Plugin completo para ciência de dados com capacidades de:\n"
            "- Ingestão de dados (CSV, Parquet, JSON) via DuckDB\n"
            "- Perfilagem automática com score de qualidade\n"
            "- Limpeza e deduplicação de dados\n"
            "- Anonimização LGPD (CPF, email, telefone)\n"
            "- Preparação de dados para LLMs\n"
            "- Execução de código Python em sandbox isolado"
        ),
        "categoria": "dados",
        "icon": "📊",
        "versao": "1.0.0",
        "autor": "Harness PME",
        "license": "Proprietary",
        "tools": [
            "ingestir_dados",
            "perfilar_dados",
            "limpar_dados",
            "anonimizar_dados",
            "preparar_dados",
            "executar_codigo_sandbox",
        ],
        "skills": ["cientista_de_dados"],
        "config_fields": [],
        "is_active": True,
        "is_system_base": True,
        "is_featured": True,
    },
    {
        "nome": "WhatsApp Business",
        "slug": "whatsapp-business",
        "descricao": "Integração com WhatsApp Business API para envio e recebimento de mensagens.",
        "descricao_longa": (
            "Plugin para integração com WhatsApp Business API:\n"
            "- Envio de mensagens de texto e mídia\n"
            "- Recebimento de mensagens via webhook\n"
            "- Gerenciamento de conversas\n"
            "- Templates de mensagens aprovados"
        ),
        "categoria": "comunicacao",
        "icon": "💬",
        "versao": "1.0.0",
        "autor": "Harness PME",
        "license": "Proprietary",
        "tools": [
            "enviar_whatsapp",
            "receber_whatsapp",
            "listar_conversas",
        ],
        "skills": ["atendente_whatsapp"],
        "config_fields": [
            {
                "name": "api_key",
                "label": "Chave da API WhatsApp",
                "type": "password",
                "required": True,
                "description": "Chave de acesso à API do WhatsApp Business",
            },
            {
                "name": "phone_number_id",
                "label": "ID do Número de Telefone",
                "type": "text",
                "required": True,
                "description": "ID do número de telefone no WhatsApp Business",
            },
        ],
        "is_active": True,
        "is_system_base": False,
        "is_featured": True,
    },
    {
        "nome": "Google Sheets",
        "slug": "google-sheets",
        "descricao": "Leitura e escrita em planilhas Google Sheets.",
        "descricao_longa": (
            "Plugin para integração com Google Sheets:\n"
            "- Ler dados de planilhas\n"
            "- Escrever dados em planilhas\n"
            "- Criar novas planilhas\n"
            "- Formatar células"
        ),
        "categoria": "produtividade",
        "icon": "📋",
        "versao": "1.0.0",
        "autor": "Harness PME",
        "license": "Proprietary",
        "tools": [
            "ler_sheets",
            "escrever_sheets",
            "criar_sheets",
        ],
        "skills": [],
        "config_fields": [
            {
                "name": "credentials_json",
                "label": "Credenciais JSON (Service Account)",
                "type": "password",
                "required": True,
                "description": "JSON com as credenciais da Service Account do Google",
            },
        ],
        "is_active": True,
        "is_system_base": False,
        "is_featured": False,
    },
    {
        "nome": "Slack",
        "slug": "slack",
        "descricao": "Integração com Slack para mensagens e canais.",
        "descricao_longa": (
            "Plugin para integração com Slack:\n"
            "- Enviar mensagens para canais\n"
            "- Receber mensagens via Events API\n"
            "- Gerenciar canais e membros"
        ),
        "categoria": "comunicacao",
        "icon": "💬",
        "versao": "1.0.0",
        "autor": "Harness PME",
        "license": "Proprietary",
        "tools": [
            "enviar_slack",
            "listar_canais_slack",
        ],
        "skills": [],
        "config_fields": [
            {
                "name": "bot_token",
                "label": "Bot Token (xoxb-...)",
                "type": "password",
                "required": True,
                "description": "Token do bot Slack com escopos necessários",
            },
        ],
        "is_active": True,
        "is_system_base": False,
        "is_featured": False,
    },
    {
        "nome": "Nota Fiscal Eletrônica",
        "slug": "nf-e",
        "descricao": "Emissão e consulta de Notas Fiscais Eletrônicas (NF-e).",
        "descricao_longa": (
            "Plugin para emissão de Notas Fiscais Eletrônicas:\n"
            "- Emitir NF-e para clientes\n"
            "- Consultar status de NF-e\n"
            "- Cancelar NF-e\n"
            "- Consultar por número"
        ),
        "categoria": "fiscal",
        "icon": "📄",
        "versao": "1.0.0",
        "autor": "Harness PME",
        "license": "Proprietary",
        "tools": [
            "emitir_nfe",
            "consultar_nfe",
            "cancelar_nfe",
        ],
        "skills": ["emissor_nfe"],
        "config_fields": [
            {
                "name": "cnpj",
                "label": "CNPJ da empresa",
                "type": "text",
                "required": True,
                "description": "CNPJ da empresa emissora",
            },
            {
                "name": "certificado_pfx",
                "label": "Certificado Digital (PFX)",
                "type": "password",
                "required": True,
                "description": "Certificado digital A1 para assinatura da NF-e",
            },
            {
                "name": "senha_certificado",
                "label": "Senha do Certificado",
                "type": "password",
                "required": True,
                "description": "Senha do certificado digital",
            },
        ],
        "is_active": True,
        "is_system_base": True,
        "is_featured": True,
    },
]


class Command(BaseCommand):
    help = "Cria presets de plugins nativos para a biblioteca"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Remove todos os presets existentes antes de criar",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            PluginPreset.objects.all().delete()
            self.stdout.write(self.style.WARNING("Todos os presets removidos."))

        created = 0
        updated = 0
        for preset_data in PRESETS:
            obj, was_created = PluginPreset.objects.update_or_create(
                slug=preset_data["slug"],
                defaults=preset_data,
            )
            if was_created:
                created += 1
                self.stdout.write(
                    self.style.SUCCESS(f"Criado: {obj.nome} ({obj.slug})")
                )
            else:
                updated += 1
                self.stdout.write(
                    self.style.NOTICE(f"Atualizado: {obj.nome} ({obj.slug})")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"\nTotal: {created} criados, {updated} atualizados"
            )
        )
