# TRACE: 008-alta-coesao-baixo-acoplamento | Gate da Política de IA na interface. | sha256:742e1980
# TRACE: politica-ia | Middleware que exige política de IA publicada antes de liberar a interface | sha256:pendente
"""Gate da Política de IA na interface.

Enquanto o tenant não publicou a política (`PoliticaIA` ativa), qualquer
rota autenticada do tenant redireciona para o canvas `/politica-ia/` — a
política vira a "página inicial" e o resto da plataforma só é liberado
depois de concluída (publicação).

Fora do gate: usuários sem tenant (super admin da plataforma), rotas de
login/logout, setup inicial, health e assets. O próprio canvas é sempre
liberado (senão não seria possível publicar).
"""

from django.shortcuts import redirect
from django.urls import resolve
from django.utils.deprecation import MiddlewareMixin

from interface_no_code.models import PoliticaIA

# Caminhos liberados mesmo sem política publicada (resolução namespace:url_name).
CAMINHOS_LIBERADOS = (
    "interface_no_code:politica_ia_detalhe",
    "interface_no_code:politica_ia_etapa",
    "interface_no_code:ativacao_trilha_acao",
    "login",
    "logout",
    "health",
    "super_admin:primeiro_acesso",
)

# Prefixos de caminho liberados (assets e admin da plataforma).
PREFIXOS_LIBERADOS = ("/static/", "/media/", "/admin/")


class PoliticaIAGateMiddleware(MiddlewareMixin):
    """Exige política de IA publicada para liberar o resto da interface.

    Depende de ``request.tenant`` (resolvido pelo
    ``TenantGatekeeperMiddleware``, que deve vir antes na lista
    ``MIDDLEWARE``).
    """

    def process_request(self, request):
        tenant = getattr(request, "tenant", None)
        if tenant is None or not request.user.is_authenticated:
            return None

        # Tenant já publicou a política: interface liberada.
        if PoliticaIA.objects.filter(tenant=tenant, ativo=True).exists():
            return None

        try:
            resolucao = resolve(request.path_info)
            chave = (
                f"{resolucao.namespace}:{resolucao.url_name}"
                if resolucao.namespace
                else resolucao.url_name
            )
        except Exception:  # noqa: BLE001 - URL não resolvida não derruba o gate
            chave = None

        if chave in CAMINHOS_LIBERADOS:
            return None

        caminho = request.path_info
        if caminho.startswith(PREFIXOS_LIBERADOS):
            return None

        # Política de IA como página inicial até a publicação.
        return redirect("interface_no_code:politica_ia_detalhe")
