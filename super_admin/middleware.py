# TRACE: 008-alta-coesao-baixo-acoplamento | Middleware de setup inicial via front-end. | sha256:0000000000000000000000000000000000000000000000000000000000000000
"""Middleware que redireciona para o primeiro acesso quando nenhum super user existe.

Só ativa na primeira inicializacao do banco (zero super users). Permite:
- /super-admin/primeiro-acesso/ (a propria rota de setup)
- /login/ (login, quando ja houver super user)
- /admin/ (Django admin como alternativa de criacao)
- /health/ e estaticos (healthcheck e assets)
Redireciona tudo o resto para /super-admin/primeiro-acesso/.
"""

from django.contrib.auth import get_user_model
from django.db.utils import OperationalError, ProgrammingError
from django.shortcuts import redirect
from django.urls import resolve
from django.utils.deprecation import MiddlewareMixin

User = get_user_model()

# Caminhos liberados mesmo sem nenhum super user cadastrado.
CAMINHOS_LIBERADOS = (
    "super_admin:primeiro_acesso",
    "login",
    "logout",
    "admin:index",
    "admin:login",
    "health",
    "static",
    "media",
)


class SetupPrimeiroAcessoMiddleware(MiddlewareMixin):
    """Redireciona para o setup inicial quando nao existe nenhum super user."""

    def _tem_super_user(self) -> bool:
        """Verifica se existe pelo menos um super user.

        Retorna False se o banco ainda nao estiver migrado (tabela ausente),
        para nao quebrar o startup antes das migrations.
        """
        try:
            return User.objects.filter(is_superuser=True).exists()
        except (OperationalError, ProgrammingError):
            return False

    def process_request(self, request):
        # So verifica quando NENHUM super user existe (primeira inicializacao).
        if self._tem_super_user():
            return None

        # Nao aplica a requisoes ja em andamento do admin/media/static/health.
        try:
            nome_url = resolve(request.path_info).url_name
            nome_namespace = resolve(request.path_info).namespace
        except Exception:
            nome_url = None
            nome_namespace = None

        chave = nome_namespace + ":" + nome_url if nome_namespace else nome_url
        if chave in CAMINHOS_LIBERADOS:
            return None

        # Libera caminhos estaticos e de admin direto por prefixo.
        caminho = request.path_info
        if (
            caminho.startswith("/static/")
            or caminho.startswith("/media/")
            or caminho.startswith("/admin/")
        ):
            return None

        # Redireciona para o setup inicial.
        return redirect("super_admin:primeiro_acesso")
