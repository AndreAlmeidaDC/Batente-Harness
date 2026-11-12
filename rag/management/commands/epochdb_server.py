# TRACE: 008-alta-coesao-baixo-acoplamento | Sobe o serviço EpochDB multi-tenant (rede interna; porta não publicada). | sha256:034386f2
"""Sobe o serviço EpochDB multi-tenant (rede interna; porta não publicada).

Cada tenant recebe uma instância isolada (``<storage>/tenants/<id>``); o
embedder é mediado pelo app (B2) via ``RAG_EMBED_URL`` — nenhum modelo ou
credencial mora neste processo. Em Compose, a porta vive na rede ``backend``
(``internal: true``), nunca publicada no host.
"""

from __future__ import annotations

import signal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from rag import config
from rag.services.servidor_multitenant import (
    ROTA_SAUDE,
    EpochDBMultiTenantServer,
    RegistroEpochDB,
    montar_http,
)

PORTA_PADRAO = 8642


class Command(BaseCommand):
    help = "Sobe o EpochDB multi-tenant (X-Tenant, allowlist ORM, rede interna)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--host",
            default="127.0.0.1",
            help="Endereço de escuta; no Compose use 0.0.0.0 (rede interna).",
        )
        parser.add_argument("--port", type=int, default=PORTA_PADRAO)
        parser.add_argument(
            "--storage-dir",
            default=None,
            help="Diretório do índice (default: EPOCHDB_STORAGE_DIR).",
        )
        parser.add_argument(
            "--timeout-criacao",
            type=float,
            default=5.0,
            help="Segundos até 503 em criação/load de instância.",
        )

    def handle(self, *args, **options):
        url_embed = str(getattr(settings, "RAG_EMBED_URL", "") or "").strip()
        if not url_embed:
            raise CommandError(
                "RAG_EMBED_URL vazio: o serviço epochdb_server não embute modelo (B2). "
                "Aponte para o app (ex.: http://app:8000)."
            )

        diretorio = options["storage_dir"] or getattr(settings, "EPOCHDB_STORAGE_DIR", "")
        if not diretorio:
            raise CommandError("EPOCHDB_STORAGE_DIR não configurado.")

        registro = RegistroEpochDB(
            diretorio,
            modelo_embedding=config.MODELO_EMBEDDINGS,
            dimensao=config.DIMENSAO_VETORIAL,
            timeout_criacao=options["timeout_criacao"],
        )
        servidor = EpochDBMultiTenantServer(registro=registro)
        httpd = montar_http(servidor, host=options["host"], porta=options["port"])

        signal.signal(signal.SIGTERM, _terminar_graciosamente)
        self.stdout.write(
            self.style.SUCCESS(
                f"EpochDB multi-tenant em {options['host']}:{httpd.server_address[1]} "
                f"(health: {options['host']}:{httpd.server_address[1]}{ROTA_SAUDE})"
            )
        )
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            self.stdout.write("\nEncerrando (SIGINT)...")
        finally:
            httpd.server_close()
            registro.fechar_tudo()


def _terminar_graciosamente(signum, frame):
    """SIGTERM (Docker) equivale a SIGINT: encerra com flush/fechamento."""
    raise KeyboardInterrupt()
