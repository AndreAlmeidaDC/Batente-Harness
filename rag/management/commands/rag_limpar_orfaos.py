"""Limpeza de embeddings órfãos do pgvector (T193/T195 — validação conjunta).

Os testes de pgvector escrevem na base de desenvolvimento, que **não** é
rollback pelo test DB. Sem esta limpeza, execuções acumulam linhas de
tenants que já não existem e queries de escopo passam a depender de lixo
prévio. O comando é a forma operacional (opcional) de auditar/limpar; a
fixture `pgvector_isolado` (em `rag/tests/conftest.py`) trata o caso dos
testes.
"""

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Remove embeddings (pgvector) cujo tenant não existe mais (órfãos de teste/dev)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="apenas conta, não apaga")

    def handle(self, *args, **options):
        from multi_tenant.models import Tenant
        from rag.base_vetorial_pgvector import _get_pg_connection

        try:
            conn = _get_pg_connection()
        except Exception as exc:  # pragma: no cover - ambiente sem Postgres
            raise CommandError(f"pgvector indisponível: {exc}") from exc

        tenants_vivos = {
            str(tenant_id) for tenant_id in Tenant.objects.values_list("id", flat=True)
        }

        with conn.cursor() as cur:
            cur.execute("SELECT id, tenant_id FROM rag_embeddings")
            orfaos = [str(rid) for rid, tid in cur.fetchall() if str(tid) not in tenants_vivos]
            if options["dry_run"]:
                self.stdout.write(
                    self.style.WARNING(
                        f"dry-run: {len(orfaos)} embedding(s) órfão(s) de "
                        f"{len(tenants_vivos)} tenant(s) vivo(s). Nada removido."
                    )
                )
                return
            if orfaos:
                cur.execute("DELETE FROM rag_embeddings WHERE id = ANY(%s)", (orfaos,))
            conn.commit()

        self.stdout.write(self.style.SUCCESS(f"Removidos {len(orfaos)} embedding(s) órfão(s)."))
